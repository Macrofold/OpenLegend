"""Shared settings, Visual Studio toolchain discovery, and WSL2 helpers for the Windows look kit.

Encoded learnings and invariants (docs/projects/weather-tech-design.md#how-to-change-and-check-the-look):
- The Rust game server uses Unix-only checkpoint code and a .so language library, so PostgreSQL,
  the language build, the synced art catalog, the disposable world, and the Rust server stay in
  Ubuntu under WSL2 (reached from Windows on 127.0.0.1 via WSL2 localhost forwarding).
- Windows uses UE-ZenDataPath (hyphen) rather than UE_ZenDataPath (underscore) for the private
  Zen cache server.
- Unreal Engine 5.9 requires an x64 Visual Studio 2022 or 2026 developer environment; on Windows
  machines with Restricted PowerShell execution policy, call VsDevCmd.bat through cmd.exe.
- Never run two Unreal clients at once or start a heavy Unreal build when disk free space is low.
"""
from __future__ import annotations

import base64
from functools import lru_cache
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

KIT = Path(__file__).resolve().parent
REPO = KIT.parents[3]
ENGINE_ROOT = Path(os.environ.get("ENGINE_ROOT", r"C:\Program Files\Epic Games\UE_5.9"))
WSL_DISTRO = os.environ.get("WSL_DISTRO", "Ubuntu")
WSL_REPO = os.environ.get("WSL_REPO", "$HOME/OpenLegend")
WSL_WORK = os.environ.get("WSL_WORK", "$HOME/OpenLegend-look")
PGPORT = int(os.environ.get("PGPORT", "5433"))
CATALOG = os.environ.get("CATALOG", "open_legend_art_catalog")
PORT = int(os.environ.get("OL_LOOK_PORT", "3242"))


def work_dir() -> Path:
    raw = os.environ.get("WORK")
    if not raw:
        sys.exit(r"Set WORK to a short folder outside the checkout, e.g. $env:WORK='C:\OpenLegend-look'")
    work = Path(raw).resolve()
    for d in ("tmp", "run", "logs", "frames", "app", "zen", "uat"):
        (work / d).mkdir(parents=True, exist_ok=True)
    return work


def jobs_count() -> int:
    if "MAX_JOBS" in os.environ:
        return max(1, int(os.environ["MAX_JOBS"]))
    cores = os.cpu_count() or 4
    return cores // 2 if cores > 4 else 2


def default_app(work: Path) -> Path:
    return work / "app" / "now" / "Windows" / "OpenLegend" / "Binaries" / "Win64" / "OpenLegend.exe"


def first_app(work: Path) -> Path:
    return work / "app" / "first" / "Windows" / "OpenLegend" / "Binaries" / "Win64" / "OpenLegend.exe"


def room(work: Path, min_gb: int) -> None:
    """Refuse to start when the work volume or system volume is below the required free space."""
    need = int(os.environ.get("MIN_FREE_GB", str(min_gb)))
    checked = set()
    for target in (work, Path(os.environ.get("SYSTEMDRIVE", "C:") + "\\")):
        anchor = target.resolve().anchor.upper()
        if anchor in checked:
            continue
        checked.add(anchor)
        free_gb = shutil.disk_usage(target).free // (1024 ** 3)
        if free_gb < need:
            sys.exit(f"Only {free_gb} GB free on {anchor}; this step wants at least {need} GB.")


def _find_vsdevcmd() -> Path:
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / (
        r"Microsoft Visual Studio\Installer\vswhere.exe"
    )
    if vswhere.is_file():
        out = subprocess.check_output(
            [str(vswhere), "-all", "-products", "*", "-property", "installationPath"],
            text=True, encoding="utf-8", errors="replace",
        )
        # Prefer VS 2026 (18) then VS 2022 (17) matching UE 5.9's supported families.
        paths = [Path(line.strip()) for line in out.splitlines() if line.strip()]
        paths.sort(key=lambda p: (0 if "\\18\\" in str(p) else 1 if "2022" in str(p) else 2, str(p)))
        for root in paths:
            candidate = root / "Common7" / "Tools" / "VsDevCmd.bat"
            if candidate.is_file():
                return candidate
    for fallback in (
        Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\Common7\Tools\VsDevCmd.bat"),
        Path(r"C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\Tools\VsDevCmd.bat"),
    ):
        if fallback.is_file():
            return fallback
    sys.exit("Visual Studio 2022 or 2026 VsDevCmd.bat not found.")


@lru_cache(maxsize=1)
def vs_environment(work: Path) -> dict[str, str]:
    """Capture the x64 Visual Studio developer environment plus private Zen and tool paths."""
    vsdevcmd = _find_vsdevcmd()
    # Use a single command string with /s /c "..." so Python never escapes quotes with \" for cmd.exe.
    cmdline = f'cmd.exe /d /s /c ""{vsdevcmd}" -arch=amd64 -host_arch=amd64 -no_logo >nul && set"'
    raw = subprocess.check_output(
        cmdline, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    env: dict[str, str] = {}
    for line in raw.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            if k:
                env[k] = v

    # Prepend work-local venv and Node/pnpm if installed there, so scripts run cleanly from any shell.
    extra_path = [str(p) for p in (work / "tools" / "venv" / "Scripts", work / "tools" / "node") if p.is_dir()]
    if extra_path:
        path_key = next((k for k in env if k.upper() == "PATH"), "PATH")
        env[path_key] = os.pathsep.join(extra_path) + os.pathsep + env.get(path_key, "")

    cores = os.cpu_count() or 4
    jobs = jobs_count()
    env["REPO"] = str(REPO)
    env["WORK"] = str(work)
    env["ENGINE_ROOT"] = str(ENGINE_ROOT)
    env["TMP"] = env["TEMP"] = str(work / "tmp")
    # Windows Unreal reads UE-ZenDataPath (hyphen).
    env["UE-ZenDataPath"] = str(work / "zen")
    env["UnrealBuildTool_BuildConfiguration__MaxParallelActions"] = str(jobs)
    unused = max(2, cores - jobs)
    env["UE_CmdLineArgs"] = (
        "-ini:Engine:[Zen.AutoLaunch]:bDesiredPortFromDataPath=True "
        f"-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads={unused} "
        "-ini:Engine:[DevOptions.Shaders]:WorkerProcessPriority=0"
    )
    return env


def vs_toolchain_flags(env: dict[str, str]) -> list[str]:
    upper = {k.upper(): v for k, v in env.items()}
    compiler = upper.get("VCTOOLSVERSION", "").strip()
    sdk = upper.get("WINDOWSSDKVERSION", "").strip().rstrip("\\/")
    major = upper.get("VISUALSTUDIOVERSION", "").split(".", 1)[0]
    family = {"17": "VisualStudio2022", "18": "VisualStudio2026"}.get(major)
    if not family or not all(re.fullmatch(r"\d+(?:\.\d+){2,3}", v) for v in (compiler, sdk)):
        sys.exit(f"Unsupported Visual Studio toolchain: VS={major!r} VC={compiler!r} SDK={sdk!r}")
    return [f"-Compiler={family}", f"-CompilerVersion={compiler}", f"-WindowsSdkVersion={sdk}"]


def run_wsl(bash_script: str, *, timeout: int = 3600, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess[str]:
    """Run a multi-line LF bash script inside WSL2 Ubuntu via base64 to avoid Windows quoting/CRLF mangling."""
    header = (
        "set -euo pipefail\n"
        'export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/usr/lib/postgresql/18/bin:$PATH"\n'
        f'export WSL_REPO="{WSL_REPO}"\n'
        f'export WSL_WORK="{WSL_WORK}"\n'
        f"export PGPORT={PGPORT}\n"
        f'export CATALOG="{CATALOG}"\n'
        f"export OL_LOOK_PORT={PORT}\n"
    )
    payload = base64.b64encode((header + bash_script.replace("\r\n", "\n")).encode("utf-8")).decode("ascii")
    return subprocess.run(
        ["wsl.exe", "-d", WSL_DISTRO, "--", "bash", "-lc", f"echo {payload} | base64 -d | bash"],
        text=True, encoding="utf-8", errors="replace",
        capture_output=capture, check=check, timeout=timeout,
    )


def win_to_wsl_path(path: Path) -> str:
    resolved = path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    rest = resolved.as_posix().split(":", 1)[1]
    return f"/mnt/{drive}{rest}"


def running_clients() -> list[str]:
    out = subprocess.check_output(
        ["tasklist.exe", "/FI", "IMAGENAME eq OpenLegend.exe", "/FO", "CSV", "/NH"],
        text=True, encoding="utf-8", errors="replace", timeout=30,
    )
    return [line.strip() for line in out.splitlines() if "OpenLegend.exe" in line]


def wait_for_client_slot() -> None:
    """Wait for any other OpenLegend.exe client to exit (up to CLIENT_WAIT seconds, default 45 min)."""
    begun = time.monotonic()
    patience = float(os.environ.get("CLIENT_WAIT", "2700"))
    while running := running_clients():
        if time.monotonic() - begun > patience:
            sys.exit("Another OpenLegend.exe client is still running:\n" + "\n".join(running))
        time.sleep(5)
