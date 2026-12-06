"""Portable repository, environment, Blender, and S3 foundation resolution for person transfer.

Eliminates hardcoded developer home paths, temporary worktree paths, and external runtime caches.
All asset outputs and foundation staging directories are guarded by `scripts/asset_workspace.py`
(`docs/asset-workflow.md#where-files-belong`).
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

sys.dont_write_bytecode = True

PACKAGE_DIR = Path(__file__).resolve().parent
ART_SCRIPTS_DIR = PACKAGE_DIR.parent
SCRIPTS_DIR = ART_SCRIPTS_DIR.parent
REPO_ROOT = SCRIPTS_DIR.parent

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(ART_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(ART_SCRIPTS_DIR))

from asset_workspace import external_output  # noqa: E402

FOUNDATION_MANIFEST_PATH = PACKAGE_DIR / "foundation-sources.json"
WARDROBE_MANIFEST_PATH = ART_SCRIPTS_DIR / "wardrobe-sources.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def subprocess_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Build subprocess environment with bytecode suppression and standard macOS binary paths."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    std_bins = ["/opt/homebrew/bin", "/usr/local/bin"]
    cur_path = env.get("PATH", "")
    missing = [p for p in std_bins if p not in cur_path.split(":")]
    if missing:
        env["PATH"] = ":".join(missing + ([cur_path] if cur_path else []))
    if extra:
        env.update(extra)
    return env


def resolve_repo_root(explicit: Path | None = None) -> Path:
    return explicit.resolve() if explicit is not None else REPO_ROOT


def _git_common_checkout_root(repo: Path) -> Path | None:
    """Resolve the shared main checkout root when running inside a linked Git worktree."""
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            check=True,
            env=subprocess_env(),
        )
        common_git = Path(res.stdout.strip())
        if not common_git.is_absolute():
            common_git = (repo / common_git).resolve()
        if common_git.name == ".git":
            return common_git.parent
    except Exception:
        pass
    return None


def load_env_key(key_name: str, repo: Path | None = None) -> str:
    """Load an API key from process environment or repository/main-worktree `.env`."""
    direct = os.environ.get(key_name, "").strip()
    if direct:
        return direct
    root = resolve_repo_root(repo)
    candidates = [root / ".env"]
    common_root = _git_common_checkout_root(root)
    if common_root is not None and (common_root / ".env") not in candidates:
        candidates.append(common_root / ".env")
    for env_path in candidates:
        if env_path.is_file():
            for line in env_path.read_text().splitlines():
                stripped = line.strip()
                if stripped.startswith(f"{key_name}="):
                    val = stripped.split("=", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
    raise RuntimeError(
        f"{key_name} not found in environment or .env (checked {', '.join(str(c) for c in candidates)})"
    )


def resolve_blender_bin(explicit: Path | str | None = None) -> Path:
    """Resolve the local Blender executable via CLI flag, env var, PATH, or standard macOS bundle."""
    raw = str(explicit).strip() if explicit else os.environ.get("OPEN_LEGEND_BLENDER_BIN", "").strip()
    if raw:
        cand = Path(raw).expanduser().resolve()
        if cand.is_file():
            return cand
        raise FileNotFoundError(f"Configured Blender binary not found: {cand}")
    for name in ("Blender", "blender"):
        found = shutil.which(name, path=subprocess_env().get("PATH"))
        if found:
            return Path(found).resolve()
    mac_default = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    if mac_default.is_file():
        return mac_default
    raise FileNotFoundError(
        "Blender executable not found; pass --blender or set OPEN_LEGEND_BLENDER_BIN."
    )


def resolve_blender_python(blender_bin: Path | None = None) -> Path:
    """Locate Blender's bundled Python interpreter (which provides `numpy` on any Blender install)."""
    b_bin = resolve_blender_bin(blender_bin)
    if b_bin.parent.name == "MacOS":
        res_dir = b_bin.parent.parent / "Resources"
        if res_dir.is_dir():
            matches = sorted(res_dir.glob("*/python/bin/python3*"))
            for m in matches:
                if m.is_file() and os.access(m, os.X_OK) and not m.name.endswith("-config"):
                    return m.resolve()
    return Path(sys.executable).resolve()


def resolve_pnpm_cmd() -> list[str]:
    env = subprocess_env()
    pnpm_bin = shutil.which("pnpm", path=env.get("PATH"))
    if pnpm_bin:
        return [pnpm_bin]
    corepack_bin = shutil.which("corepack", path=env.get("PATH"))
    if corepack_bin:
        return [corepack_bin, "pnpm"]
    raise FileNotFoundError("Neither `pnpm` nor `corepack` found in PATH.")


def resolve_workspace_root(explicit: Path | str | None = None) -> Path:
    """Resolve the external art workspace root (never inside any Git checkout)."""
    raw = str(explicit).strip() if explicit else os.environ.get("OPEN_LEGEND_ASSET_WORKSPACE", "").strip()
    if not raw:
        default_ws = Path.home() / "Documents/ChatGPT/OpenLegend-art"
        if default_ws.is_dir():
            return external_output(default_ws)
        raise ValueError(
            "Pass --workspace /absolute/outside/repo or set OPEN_LEGEND_ASSET_WORKSPACE; "
            "see docs/asset-workflow.md."
        )
    ws = external_output(raw)
    ws.mkdir(parents=True, exist_ok=True)
    return ws


def get_transfer_cache_dir(explicit: Path | None = None) -> Path:
    """Return an external disk cache directory for raw CG solves, donor grids, and garment bindings."""
    if explicit is not None:
        c_dir = external_output(explicit)
        c_dir.mkdir(parents=True, exist_ok=True)
        return c_dir
    env_val = os.environ.get("OPEN_LEGEND_PERSON_TRANSFER_CACHE_DIR", "").strip()
    if env_val:
        c_dir = external_output(env_val)
        c_dir.mkdir(parents=True, exist_ok=True)
        return c_dir
    ws = resolve_workspace_root(None)
    study_cache = ws / "2026-11-12-body-reference-family/study/family-20261113/fits/_raw_fit_cache"
    if study_cache.parent.is_dir():
        c_dir = external_output(study_cache)
    else:
        c_dir = external_output(ws / "person-transfer-foundation/v1/_cache")
    c_dir.mkdir(parents=True, exist_ok=True)
    return c_dir


def resolve_foundation_manifest_path(explicit: Path | str | None = None) -> Path:
    raw = str(explicit).strip() if explicit else os.environ.get("OPEN_LEGEND_PERSON_TRANSFER_PROFILE", "").strip()
    if raw:
        cand = Path(raw).expanduser().resolve()
        if not cand.is_file():
            raise FileNotFoundError(f"Foundation profile JSON not found: {cand}")
        return cand
    return FOUNDATION_MANIFEST_PATH


def load_foundation_manifest(profile_path: Path | str | None = None) -> dict:
    return json.loads(resolve_foundation_manifest_path(profile_path).read_text())


def load_wardrobe_manifest(manifest_path: Path | str | None = None) -> dict:
    """Load the hash-pinned wardrobe & armor source manifest (`scripts/art/wardrobe-sources.json`)."""
    target = Path(manifest_path).expanduser().resolve() if manifest_path else WARDROBE_MANIFEST_PATH
    if not target.is_file():
        raise FileNotFoundError(f"Wardrobe sources manifest not found: {target}")
    return json.loads(target.read_text(encoding="utf-8"))


def assert_not_forbidden_source(
    candidate_path: Path | str,
    *,
    npz_key: str | None = None,
    manifest: dict | None = None,
    wardrobe_manifest: dict | None = None,
) -> None:
    """Fail closed if `candidate_path` (or `candidate_path#npz_key`) matches any `forbiddenInputs` rule.

    Prevents scripts from loading retired Peacock arrays (`authoring-controls.npz`,
    `transfer-arrays.npz#donorRaw`, `headSkin.npz#full`), rejected `V10` (`zero_warp_family_v1/`) or
    `Dec 1` (`MH_ConformedMale_Head.fbx`) outputs, stock MetaHuman `Orlando` presets, or browser-era
    `gate3` floor GLBs as authoritative geometry inputs.
    """
    import fnmatch

    norm = str(candidate_path).replace("\\", "/")
    norm_with_key = f"{norm}#{npz_key}" if npz_key else norm
    docs = [manifest or load_foundation_manifest()]
    if wardrobe_manifest is not None:
        docs.append(wardrobe_manifest)
    elif WARDROBE_MANIFEST_PATH.is_file():
        docs.append(load_wardrobe_manifest())

    for doc in docs:
        for rule in doc.get("forbiddenInputs", []):
            pat = str(rule["pattern"]).replace("\\", "/")
            target_str = norm_with_key if "#" in pat else norm
            if pat in target_str or fnmatch.fnmatch(target_str, f"*{pat}*"):
                raise ValueError(
                    f"Forbidden input blocked by source manifest ({pat!r}): {norm_with_key}\n"
                    f"Reason: {rule.get('reason', 'disallowed source')}"
                )


def resolve_verified_ue5_support_sources(
    coordinate_id: str,
    workspace: Path | None = None,
    profile_path: Path | str | None = None,
) -> dict[str, Path]:
    """Resolve and SHA-256-verify the pinned UE5 inputs for one 9-grid support (`M000-F000`..`M100-F100`).

    Performs full-file SHA-256 verification on `visualTarget2D`, `cleanDonor3D`, `solvedLod0Body`,
    `linenBriefsSourceGlb`, and `regressionFloorBoard` from `authoritativeUe5Sources.supports[coordinate_id]`.
    Callers should call this once at startup and record the returned paths + hashes in their output `receipt.json`.
    """
    ws = resolve_workspace_root(workspace)
    manifest = load_foundation_manifest(profile_path)
    supports = manifest.get("authoritativeUe5Sources", {}).get("supports", {})
    if coordinate_id not in supports:
        raise KeyError(
            f"Coordinate {coordinate_id!r} not in authoritativeUe5Sources.supports (expected one of {sorted(supports)})"
        )
    entry = supports[coordinate_id]
    out: dict[str, Path] = {}
    for role_key in (
        "visualTarget2D",
        "cleanDonor3D",
        "solvedLod0Body",
        "linenBriefsSourceGlb",
        "regressionFloorBoard",
    ):
        spec = entry[role_key]
        path = (ws / spec["workspaceRel"]).resolve()
        assert_not_forbidden_source(path, npz_key=spec.get("npzKey"), manifest=manifest)
        if not path.is_file():
            raise FileNotFoundError(
                f"Missing pinned {role_key} for {coordinate_id}: {path} (from foundation-sources.json)"
            )
        actual_sha = sha256_file(path)
        if actual_sha != spec["sha256"]:
            raise ValueError(
                f"SHA-256 mismatch on {coordinate_id}.{role_key} ({path}): "
                f"expected {spec['sha256']}, got {actual_sha}"
            )
        out[role_key] = path
    return out


def resolve_verified_ue5_canonical_head_sources(
    workspace: Path | None = None,
    profile_path: Path | str | None = None,
) -> dict[str, Path]:
    """Resolve and SHA-256-verify the owner-confirmed Column 1 Pre-UE5 canonical head & neutral LOD0 containers."""
    ws = resolve_workspace_root(workspace)
    manifest = load_foundation_manifest(profile_path)
    head_src = manifest.get("authoritativeUe5Sources", {}).get("canonicalHeadSource", {})
    if not head_src:
        raise KeyError("authoritativeUe5Sources.canonicalHeadSource missing from foundation-sources.json")
    out: dict[str, Path] = {}
    for role_key, spec in head_src.items():
        path = (ws / spec["workspaceRel"]).resolve()
        assert_not_forbidden_source(path, npz_key=spec.get("npzKey"), manifest=manifest)
        if not path.is_file():
            raise FileNotFoundError(f"Missing pinned canonicalHeadSource.{role_key}: {path}")
        actual_sha = sha256_file(path)
        if actual_sha != spec["sha256"]:
            raise ValueError(
                f"SHA-256 mismatch on canonicalHeadSource.{role_key} ({path}): "
                f"expected {spec['sha256']}, got {actual_sha}"
            )
        out[role_key] = path
    return out


def _matches_role_hash(path: Path, spec: dict) -> bool:
    if not path.is_file():
        return False
    accepted = {spec["sha256"], *spec.get("acceptedAlternateSha256s", [])}
    return sha256_file(path) in accepted


def _find_existing_role_file(workspace: Path, spec: dict) -> Path | None:
    candidates = [workspace / spec["workspaceRel"]]
    for rel in spec.get("legacyStudyCandidates", []):
        candidates.append(workspace / rel)
    for cand in candidates:
        if _matches_role_hash(cand, spec):
            return cand.resolve()
    return None


def _pull_index_to_staging(repo: Path, index_rel: str, staging_dir: Path, member: str) -> Path:
    env = subprocess_env()
    tsx_cli = repo / "node_modules/tsx/dist/cli.mjs"
    node_bin = shutil.which("node", path=env.get("PATH"))
    if tsx_cli.is_file() and node_bin:
        cmd = [
            node_bin,
            f"--env-file-if-exists={repo / '.env'}",
            str(tsx_cli),
            str(repo / "scripts/assets.ts"),
            "workspace",
            "--index",
            str(repo / index_rel),
            "--output",
            str(staging_dir),
        ]
    else:
        pnpm_cmd = resolve_pnpm_cmd()
        cmd = [
            *pnpm_cmd,
            "--dir",
            str(repo),
            "assets",
            "workspace",
            "--index",
            str(repo / index_rel),
            "--output",
            str(staging_dir),
        ]
    cmd.extend(["--path", member])
    res = subprocess.run(cmd, capture_output=True, text=True, env=subprocess_env())
    if res.returncode != 0:
        stderr = (res.stderr or res.stdout or "").strip()
        hint = (
            "\nHint: authenticate AWS first via `aws login --profile openlegend --region us-east-2`."
            if ("expired" in stderr.lower() or "sso" in stderr.lower() or "credentials" in stderr.lower())
            else ""
        )
        raise RuntimeError(
            f"Failed to restore S3 index {index_rel} ({member}):\n{stderr[-1600:]}{hint}"
        )
    return staging_dir / member


def _under_directory(root: Path, relative: str) -> Path:
    target = external_output(root / relative)
    if root not in target.parents:
        raise ValueError(f"Foundation output escaped its workspace: {relative}")
    return target


def _install_restored_file(source: Path, target: Path) -> None:
    """Publish a complete file without overwriting a local edit."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".person-transfer-", dir=target.parent) as tmp:
        staged = Path(tmp) / target.name
        shutil.copyfile(source, staged)
        staged.chmod(0o600)
        try:
            os.link(staged, target)
        except FileExistsError:
            if not target.is_file() or sha256_file(target) != sha256_file(staged):
                raise FileExistsError(f"Foundation restore would overwrite a different file: {target}")


def _restore_concept_sheet(repo: Path, index: str, root: Path, spec: dict) -> Path:
    root = external_output(root)
    target = _under_directory(root, spec["memberPath"])
    if _matches_role_hash(target, spec):
        return target
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ol-concept-pull-", dir=root) as tmp:
        staged = _pull_index_to_staging(repo, index, Path(tmp) / "download", spec["memberPath"])
        if not _matches_role_hash(staged, spec):
            raise ValueError(f"SHA-256 verification failed for the concept sheet: {spec['memberPath']}")
        _install_restored_file(staged, target)
    return target


def bootstrap_foundation(
    workspace: Path | None = None,
    repo: Path | None = None,
    verify_only: bool = False,
    include_grid9: bool = False,
    profile_path: Path | str | None = None,
) -> dict[str, Path]:
    """Verify or materialize all S3-archived foundation inputs inside `workspace`."""
    ws = resolve_workspace_root(workspace)
    root = resolve_repo_root(repo)
    manifest = load_foundation_manifest(profile_path)
    roles: dict[str, dict] = manifest["roles"]

    resolved: dict[str, Path] = {}
    missing_roles: list[str] = []
    for role_name, spec in roles.items():
        found = _find_existing_role_file(ws, spec)
        if found is not None:
            resolved[role_name] = found
        else:
            missing_roles.append(role_name)

    if missing_roles and verify_only:
        raise FileNotFoundError(
            "Missing person-transfer foundation roles in workspace "
            f"{ws}: {', '.join(missing_roles)}. Run `scripts/art/person-transfer.py bootstrap --workspace {ws}`."
        )

    if missing_roles:
        with tempfile.TemporaryDirectory(prefix="ol-foundation-pull-", dir=ws) as tmp_s:
            tmp_root = Path(tmp_s)
            pulled_archives: dict[tuple[str, str], Path] = {}
            for role_index, role_name in enumerate(missing_roles):
                spec = roles[role_name]
                dst = _under_directory(ws, spec["workspaceRel"])
                idx_rel = spec["index"]
                stage_role = tmp_root / f"role-{role_index}"
                staged_files: list[tuple[Path, Path]] = []

                if "memberPath" in spec:
                    staged = _pull_index_to_staging(root, idx_rel, stage_role, spec["memberPath"])
                    staged_files.append((staged, dst))
                elif "archiveMember" in spec:
                    arch_key = (idx_rel, spec["archiveMember"])
                    if arch_key not in pulled_archives:
                        # Also check if archive already exists locally in workspace before S3 pull
                        local_arch = list(ws.rglob(Path(spec["archiveMember"]).name))
                        idx_doc = json.loads((root / idx_rel).read_text())
                        expected_arch_sha = idx_doc["files"][spec["archiveMember"]]["sha256"]
                        matched_arch = next(
                            (p for p in local_arch if p.is_file() and sha256_file(p) == expected_arch_sha),
                            None,
                        )
                        if matched_arch is not None:
                            pulled_archives[arch_key] = matched_arch
                        else:
                            stage_sub = tmp_root / f"archive-{len(pulled_archives)}"
                            pulled_archives[arch_key] = _pull_index_to_staging(
                                root, idx_rel, stage_sub, spec["archiveMember"]
                            )

                    arch_path = pulled_archives[arch_key]
                    stage_role.mkdir()
                    if arch_path.name.endswith(".tar.gz"):
                        staged = stage_role / dst.name
                        with tarfile.open(arch_path, "r:gz") as tf:
                            entry = tf.getmember(spec["innerPath"])
                            if not entry.isfile():
                                raise FileNotFoundError(f"{spec['innerPath']} missing in {arch_path}")
                            with tf.extractfile(entry) as raw, staged.open("xb") as output:
                                shutil.copyfileobj(raw, output)
                        staged_files.append((staged, dst))
                    elif arch_path.name.endswith(".zip"):
                        pkg_root = dst.parent
                        prefix = spec["innerDirPrefix"]
                        with zipfile.ZipFile(arch_path) as zf:
                            for member in zf.namelist():
                                if member.startswith(prefix) and not member.endswith("/"):
                                    rel_inner = member[len(prefix) :]
                                    target = _under_directory(pkg_root, rel_inner)
                                    staged = _under_directory(stage_role, rel_inner)
                                    staged.parent.mkdir(parents=True, exist_ok=True)
                                    with zf.open(member) as raw, staged.open("xb") as output:
                                        shutil.copyfileobj(raw, output)
                                    staged_files.append((staged, target))
                    else:
                        raise ValueError(f"Unsupported archive format: {arch_path}")

                staged_role = next((source for source, target in staged_files if target == dst), None)
                if staged_role is None or not _matches_role_hash(staged_role, spec):
                    raise ValueError(f"SHA-256 verification failed for foundation role {role_name}: {dst}")
                for staged, target in staged_files:
                    if target != dst:
                        _install_restored_file(staged, target)
                _install_restored_file(staged_role, dst)
                resolved[role_name] = dst.resolve()

    if include_grid9 and manifest.get("grid9ConceptSheets"):
        grid_cfg = manifest["grid9ConceptSheets"]
        grid_dir = _under_directory(ws, grid_cfg["studySubdir"])
        for meta in grid_cfg["coordinates"].values():
            if _matches_role_hash(_under_directory(grid_dir, meta["memberPath"]), meta):
                continue
            if verify_only:
                raise FileNotFoundError(f"Missing exact concept sheet: {meta['memberPath']}")
            _restore_concept_sheet(root, grid_cfg["index"], grid_dir, meta)

    return resolved


def resolve_grid9_concept_sheet(
    subject_id: str,
    workspace: Path | None = None,
    study_dir: Path | None = None,
    repo: Path | None = None,
    auto_pull: bool = True,
    profile_path: Path | str | None = None,
) -> Path | None:
    """Resolve an approved `grid-9` turnaround PNG (`c14`..`c22`) for `M{000|050|100}-F{000|050|100}`."""
    manifest = load_foundation_manifest(profile_path)
    grid_cfg = manifest.get("grid9ConceptSheets")
    if not grid_cfg:
        return None
    coords = grid_cfg.get("coordinates", {})
    key = subject_id.upper()
    if key not in coords:
        return None
    meta = coords[key]
    search_roots: list[Path] = []
    if study_dir is not None:
        search_roots.append(study_dir / "grid-9-20261112")
    if workspace is not None:
        search_roots.append(workspace / grid_cfg["studySubdir"])
    else:
        try:
            search_roots.append(resolve_workspace_root(None) / grid_cfg["studySubdir"])
        except Exception:
            pass

    for s_root in search_roots:
        cand = s_root / meta["memberPath"]
        if cand.is_file() and sha256_file(cand) == meta["sha256"]:
            return cand.resolve()

    if auto_pull and search_roots:
        return _restore_concept_sheet(resolve_repo_root(repo), grid_cfg["index"], search_roots[0], meta)
    return None
