#!/usr/bin/env python3
"""Shared Unreal Engine 5.9.0 external studio workspace and headless commandlet helpers.

Keeps all generated `.uasset`/`.ubulk`, shader caches, and look-dev captures strictly
outside Git (under `$OPEN_LEGEND_ASSET_WORKSPACE`) while mirroring the exact checked-in
`apps/unreal/OpenLegend.uproject` plugin configuration and `apps/unreal/Config/*.ini` files.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

UNREAL_APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = UNREAL_APP_DIR.parents[1]
EXPECTED_UE_VERSION = (5, 9, 0)


def resolve_ue_engine(explicit: str | Path | None = None) -> Path:
    """Resolve and validate the pinned Unreal Engine 5.9.0 installation directory."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_engine = os.environ.get("OPEN_LEGEND_UE_ENGINE")
    if env_engine:
        candidates.append(Path(env_engine))
    if sys.platform == "win32":
        candidates.append(Path(r"C:\Program Files\Epic Games\UE_5.9"))
    elif sys.platform == "darwin":
        candidates.append(Path("/Users/Shared/Epic Games/UE_5.9"))
        candidates.append(Path("/Applications/Epic Games/UE_5.9"))

    for root in candidates:
        version_file = root / "Engine" / "Build" / "Build.version"
        if not version_file.is_file():
            continue
        version = json.loads(version_file.read_text(encoding="utf-8-sig"))
        actual = (version["MajorVersion"], version["MinorVersion"], version["PatchVersion"])
        if actual != EXPECTED_UE_VERSION:
            raise ValueError(f"Expected UE {EXPECTED_UE_VERSION}, found {actual} at {root}")
        return root.resolve()
    raise FileNotFoundError(
        "Unreal Engine 5.9.0 not found. Pass --engine or set OPEN_LEGEND_UE_ENGINE."
    )


def resolve_editor_cmd(engine_root: Path, *, use_gui_binary: bool = False) -> Path:
    """Return the native UnrealEditor-Cmd (or UnrealEditor) executable."""
    if sys.platform == "win32":
        name = "UnrealEditor.exe" if use_gui_binary else "UnrealEditor-Cmd.exe"
        exe = engine_root / "Engine" / "Binaries" / "Win64" / name
    elif sys.platform == "darwin":
        name = "UnrealEditor" if use_gui_binary else "UnrealEditor-Cmd"
        exe = engine_root / "Engine" / "Binaries" / "Mac" / name
    else:
        raise ValueError(f"Unsupported host platform for UE studio automation: {platform.platform()}")
    if not exe.is_file():
        raise FileNotFoundError(f"Missing Unreal editor binary: {exe}")
    return exe


def resolve_asset_workspace(explicit: str | Path | None = None) -> Path:
    """Resolve `$OPEN_LEGEND_ASSET_WORKSPACE` and verify it lies outside every Git checkout."""
    raw = explicit or os.environ.get("OPEN_LEGEND_ASSET_WORKSPACE")
    if not raw:
        raise ValueError("Set OPEN_LEGEND_ASSET_WORKSPACE (e.g. C:\\dev\\Art\\OpenLegend-art) or pass --workspace.")
    ws = Path(raw).expanduser().resolve()
    if any((anc / ".git").exists() for anc in (ws, *ws.parents)):
        raise ValueError(f"Asset workspace must sit strictly outside every Git checkout: {ws}")
    ws.mkdir(parents=True, exist_ok=True)
    return ws


def stage_studio_project(studio_dir: Path, *, include_cpp_source: bool = False) -> Path:
    """Sync `OpenLegend.uproject` and `Config/*.ini` into an external UE 5.9 studio project.

    By default strips `"Modules"` so headless art/material/capture commandlets run cleanly
    without compiling the C++ game DLL into the studio workspace; pass `include_cpp_source=True`
    when testing full C++ game/editor compilation outside Git.
    """
    studio_dir = studio_dir.expanduser().resolve()
    if any((anc / ".git").exists() for anc in (studio_dir, *studio_dir.parents)):
        raise ValueError(f"Studio project directory must sit outside Git: {studio_dir}")
    studio_dir.mkdir(parents=True, exist_ok=True)

    uproj_data = json.loads((UNREAL_APP_DIR / "OpenLegend.uproject").read_text(encoding="utf-8"))
    if not include_cpp_source:
        uproj_data.pop("Modules", None)
    if (studio_dir / "Plugins" / "OpenLegendArtTools" / "OpenLegendArtTools.uplugin").is_file():
        plugins = uproj_data.setdefault("Plugins", [])
        if not any(p.get("Name") == "OpenLegendArtTools" for p in plugins):
            plugins.append({"Name": "OpenLegendArtTools", "Enabled": True})
    uproj_path = studio_dir / "OpenLegendStudio.uproject"
    uproj_path.write_text(json.dumps(uproj_data, indent=2) + "\n", encoding="utf-8")

    cfg_dst = studio_dir / "Config"
    cfg_dst.mkdir(parents=True, exist_ok=True)
    for ini_file in (UNREAL_APP_DIR / "Config").glob("*.ini"):
        shutil.copyfile(ini_file, cfg_dst / ini_file.name)
    # Keep Substrate, Virtual Shadow Maps, Inclusive Skin Cache, and SM6 enabled inside the isolated
    # character look-dev studio without altering main's live outdoor CSM/SM5/non-Substrate renderer
    # settings before Gate 3 cutover.
    studio_engine_ini = cfg_dst / "DefaultEngine.ini"
    if studio_engine_ini.is_file():
        ini_text = studio_engine_ini.read_text(encoding="utf-8")
        marker = "[/Script/Engine.RendererSettings]\n"
        studio_renderer_flags = (
            "r.Substrate=True\n"
            "r.Substrate.ProjectGBufferFormat=0\n"
            "r.Shadow.Virtual.Enable=1\n"
            "r.ContactShadows=1\n"
        )
        if marker in ini_text and "r.Substrate=True" not in ini_text:
            ini_text = ini_text.replace(marker, marker + studio_renderer_flags, 1)
        ini_text = ini_text.replace("r.SkinCache.DefaultBehavior=0", "r.SkinCache.DefaultBehavior=1", 1)
        win_marker = "[/Script/WindowsTargetPlatform.WindowsTargetSettings]\nDefaultGraphicsRHI=DefaultGraphicsRHI_DX12\n"
        if win_marker in ini_text and "+D3D12TargetedShaderFormats=PCD3D_SM6" not in ini_text:
            ini_text = ini_text.replace(
                win_marker,
                win_marker + "+D3D12TargetedShaderFormats=PCD3D_SM6\n",
                1,
            )
        studio_engine_ini.write_text(ini_text, encoding="utf-8")

    if include_cpp_source:
        src_dst = studio_dir / "Source"
        if src_dst.exists():
            shutil.rmtree(src_dst)
        shutil.copytree(UNREAL_APP_DIR / "Source", src_dst)
        uproj_path = studio_dir / "OpenLegend.uproject"
        shutil.copyfile(UNREAL_APP_DIR / "OpenLegend.uproject", uproj_path)

    return uproj_path


def _run_subprocess_with_timeout(
    cmd: list[str],
    *,
    env: dict[str, str] | None = None,
    log_path: Path | None = None,
    timeout_sec: int = 300,
) -> int:
    """Run an Unreal Editor subprocess with a hard wall-clock timeout and full process-tree kill on hang."""
    stdout_target = None
    fh = None
    try:
        if log_path is not None:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            fh = log_path.open("wb")
            stdout_target = fh
        proc = subprocess.Popen(
            cmd,
            stdout=stdout_target,
            stderr=subprocess.STDOUT if stdout_target is not None else None,
            env=env,
        )
        try:
            return proc.wait(timeout=max(int(timeout_sec), 10))
        except subprocess.TimeoutExpired:
            # Kill entire UE process tree (UnrealEditor-Cmd + ShaderCompileWorker children) cleanly!
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
            else:
                proc.kill()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                pass
            raise TimeoutError(
                f"Unreal Editor process (pid={proc.pid}) timed out after {timeout_sec}s and was terminated. "
                f"Log: {log_path or '<stdout>'}"
            )
    finally:
        if fh is not None:
            fh.close()


def run_ue_python(
    engine_root: Path,
    uproject: Path,
    script: Path,
    script_args: list[str] | None = None,
    *,
    nullrhi: bool = True,
    extra_ue_args: list[str] | None = None,
    log_path: Path | None = None,
    timeout_sec: int = 300,
) -> int:
    """Run a Python script inside Unreal Engine 5.9.0 headless commandlet with hard timeout protection."""
    editor_cmd = resolve_editor_cmd(engine_root, use_gui_binary=False)
    # Forward slashes avoid Unreal's FParse::Value unescaping `\t`/`\u` inside `-Script=...`.
    script_arg = script.resolve().as_posix()
    if script_args:
        normalized = [a.replace("\\", "/") for a in script_args]
        quoted = " ".join(
            f'"{a}"' if " " in a else a for a in normalized
        )
        script_arg = f"{script_arg} {quoted}"

    cmd = [
        str(editor_cmd),
        str(uproject.resolve()),
        "-run=pythonscript",
        f"-Script={script_arg}",
        "-unattended",
        "-nosplash",
        "-nop4",
        "-nosound",
        "-stdout",
        "-FullStdOutLogOutput",
    ]
    if nullrhi:
        cmd.append("-nullrhi")
    else:
        cmd.append("-AllowCommandletRendering")
        if sys.platform == "win32":
            cmd.extend(["-d3d12", "-sm6"])
    if extra_ue_args:
        cmd.extend(extra_ue_args)

    return _run_subprocess_with_timeout(cmd, log_path=log_path, timeout_sec=timeout_sec)


def run_ue_editor_script(
    engine_root: Path,
    uproject: Path,
    script: Path,
    args_json: Path | None = None,
    *,
    tick_loop: bool = False,
    extra_ue_args: list[str] | None = None,
    log_path: Path | None = None,
    timeout_sec: int = 300,
) -> int:
    """Run a Python script inside an offscreen UE 5.9.0 Editor session (with Slate + GPU initialized).

    When `tick_loop=False` (default), uses `-ExecutePythonScript=...` for synchronous editor APIs
    like `MetaHumanCharacterExportBlueprintLibrary`. When `tick_loop=True`, uses `-ExecCmds=py ...`
    so the real Editor tick loop (`UWorld::Tick`, `SkeletalMeshComponent`, `ABP_Body_PostProcess`,
    Morph Targets, and Lumen temporal accumulation) executes via `register_slate_post_tick_callback`
    until the script calls `unreal.SystemLibrary.quit_editor()`. Always enforces `timeout_sec`.
    """
    editor_cmd = resolve_editor_cmd(engine_root, use_gui_binary=False)
    script_arg = (
        f"-ExecCmds=py {script.resolve().as_posix()}"
        if tick_loop
        else f"-ExecutePythonScript={script.resolve().as_posix()}"
    )
    cmd = [
        str(editor_cmd),
        str(uproject.resolve()),
        script_arg,
        "-unattended",
        "-nosplash",
        "-nop4",
        "-nosound",
        "-RenderOffscreen",
        "-stdout",
        "-FullStdOutLogOutput",
    ]
    if sys.platform == "win32":
        cmd.extend(["-d3d12", "-sm6"])
    if extra_ue_args:
        cmd.extend(extra_ue_args)

    env = os.environ.copy()
    if args_json is not None:
        env["OPEN_LEGEND_UE_ARGS_JSON"] = args_json.resolve().as_posix()

    return _run_subprocess_with_timeout(cmd, env=env, log_path=log_path, timeout_sec=timeout_sec)
