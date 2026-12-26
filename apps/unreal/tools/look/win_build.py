"""Rebuild only what changed in the staged Win64 Unreal client (Windows counterpart of build.sh).

Usage:
  python -X utf8 win_build.py art NAME...   after editing import_current_art.py or a .ush file
                                            Names: all | terrain trunk canopy weather plants reveal fire
  python -X utf8 win_build.py cpp           after editing C++ or a runtime .usf shader
  python -X utf8 win_build.py editor        before `cook`, after changing a C++ class/asset type
  python -X utf8 win_build.py cook          after adding or removing an asset (full incremental cook)
  python -X utf8 win_build.py first         the first complete build into WORK/app/first and WORK/app/now

Encoded learnings and invariants (docs/projects/weather-tech-design.md#how-to-change-and-check-the-look):
- Content-based sync (SHA-256 comparison) copies only actually changed files into WORK/stage/project
  so UBT never recompiles untouched translation units due to timestamp churn.
- Fast `art` rebuild runs shared regenerate_art.py, then incremental UnrealEditor-Cmd -run=Cook
  and UnrealPak IoStore repack reusing PakCommands.txt / IoStoreCommands.txt written by `first`/`cook`,
  falling back cleanly to `cook` only if the set of .uasset files changed.
- WORK/app/first is never overwritten once created; all incremental rebuilds update WORK/app/now only.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from win_env import (
    ENGINE_ROOT, KIT, REPO, jobs_count, room, vs_environment, vs_toolchain_flags, work_dir,
)

T0 = time.monotonic()


def stamp(msg: str) -> None:
    print(f"[{time.monotonic() - T0:.0f}s] {msg}", flush=True)


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sync_tree_by_content(src: Path, dst: Path, *, exclude: set[str] | None = None, delete: bool = False) -> int:
    """Copy only files whose content differs so timestamps stay stable for incremental UBT builds."""
    exclude = exclude or set()
    changed = 0
    seen: set[Path] = set()
    for root, dirs, files in os.walk(src):
        rel_dir = Path(root).relative_to(src)
        dirs[:] = [d for d in dirs if d not in exclude and (rel_dir / d).as_posix() not in exclude]
        for name in files:
            if name in exclude:
                continue
            rel = rel_dir / name
            if rel.parts and rel.parts[0] in exclude:
                continue
            seen.add(rel)
            s = src / rel
            d = dst / rel
            if not d.is_file() or d.stat().st_size != s.stat().st_size or _sha256(d) != _sha256(s):
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(s, d)
                changed += 1
    if delete and dst.is_dir():
        for existing in list(dst.rglob("*")):
            if existing.is_file():
                rel = existing.relative_to(dst)
                if rel not in seen:
                    existing.unlink()
                    changed += 1
    return changed


def sync_source(project: Path) -> None:
    c1 = sync_tree_by_content(REPO / "apps" / "unreal" / "Source", project / "Source", delete=True)
    c2 = sync_tree_by_content(REPO / "apps" / "unreal" / "tools", project / "tools", exclude={"look", "__pycache__"})
    stamp(f"synced source ({c1} Source, {c2} tools changed)")


def asset_list_hash(project: Path) -> str:
    content = project / "Content"
    names = sorted(p.relative_to(content).as_posix() for p in content.rglob("*.uasset"))
    return hashlib.sha256("\n".join(names).encode("utf-8")).hexdigest()


def run_bat(bat: Path, args: list[str], env: dict[str, str], log: Path, *, timeout: int = 7200) -> int:
    cmd_exe = Path(env.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "cmd.exe"
    # Match package.py's safe cmd.exe quoting so %VAR% is never expanded.
    quoted = " ".join(f'"{p}"' for p in [str(bat), *args])
    cmdline = f'"{cmd_exe}" /d /v:off /s /c "{quoted}"'
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb") as out:
        return subprocess.run(cmdline, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=timeout).returncode


def print_log_errors(log: Path, limit: int = 35) -> None:
    if not log.is_file():
        return
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    hits = [l for l in lines if "error" in l.lower() and "0 error" not in l.lower()]
    for l in (hits[:limit] if hits else lines[-limit:]):
        print(l[:300])


def compile_target(work: Path, project: Path, target_name: str, extra: list[str] | None = None) -> None:
    env = vs_environment(work)
    flags = vs_toolchain_flags(env)
    ubt_cfg = project / "Saved" / "UnrealBuildTool"
    ubt_cfg.mkdir(parents=True, exist_ok=True)
    (ubt_cfg / "BuildConfiguration.xml").write_text(
        '<?xml version="1.0" encoding="utf-8" ?>'
        '<Configuration xmlns="https://www.unrealengine.com/BuildConfiguration">'
        "<ParallelExecutor><ProcessPriority>Normal</ProcessPriority></ParallelExecutor>"
        "</Configuration>\n",
        encoding="utf-8",
    )
    bat = ENGINE_ROOT / "Engine" / "Build" / "BatchFiles" / "Build.bat"
    log_out = work / "logs" / f"compile-{target_name}.out"
    log_ubt = work / "logs" / f"compile-{target_name}.log"
    args = [
        target_name, "Win64", "Development",
        f"-Project={project / 'OpenLegend.uproject'}",
        *flags, "-NoMutex", f"-MaxParallelActions={jobs_count()}",
        f"-log={log_ubt}", *(extra or []),
    ]
    code = run_bat(bat, args, env, log_out, timeout=5400)
    if code:
        print_log_errors(log_out)
        sys.exit(f"Compile {target_name} failed (exit {code}); see {log_out}")


def run_package(work: Path, project: Path, extra: list[str]) -> None:
    env = vs_environment(work).copy()
    flags = vs_toolchain_flags(env)
    uat_dir = work / "uat"
    (uat_dir / "Logs").mkdir(parents=True, exist_ok=True)
    env["uebp_UATMutexNoWait"] = "1"
    env["uebp_EngineSavedFolder"] = str(uat_dir)
    env["uebp_LogFolder"] = str(uat_dir / "Logs")
    bat = ENGINE_ROOT / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
    log_out = work / "logs" / "package.out"
    args = [
        "BuildCookRun", "-nocompileuat", "-unattended", "-nop4", "-utf8output", "-nosign",
        f"-project={project / 'OpenLegend.uproject'}",
        "-target=OpenLegend", "-targetplatform=Win64", "-clientarchitecture=x64",
        "-clientconfig=Development", "-map=/Engine/Maps/Entry",
        "-cook", "-stage", "-pak", "-iostore", "-nodebuginfo",
        f"-ubtargs={' '.join(flags)}",
        *extra,
    ]
    code = run_bat(bat, args, env, log_out, timeout=7200)
    if code:
        print_log_errors(log_out)
        sys.exit(f"BuildCookRun failed (exit {code}); see {log_out}")
    (work / "run" / "packed-assets").write_text(asset_list_hash(project), encoding="utf-8")


def place_paks(work: Path, project: Path) -> None:
    src = project / "Saved" / "StagedBuilds" / "Windows" / "OpenLegend" / "Content" / "Paks"
    dst = work / "app" / "now" / "Windows" / "OpenLegend" / "Content" / "Paks"
    if not src.is_dir():
        sys.exit(f"Missing staged Paks directory: {src}")
    dst.mkdir(parents=True, exist_ok=True)
    for old in dst.glob("*"):
        if old.is_file():
            old.unlink()
    for f in src.glob("*"):
        if f.is_file():
            shutil.copy2(f, dst / f.name)
    stamp(f"content placed in {dst}")


def do_first(work: Path, project: Path) -> None:
    first_dir = work / "app" / "first"
    now_dir = work / "app" / "now"
    if first_dir.exists() or now_dir.exists():
        sys.exit(f"{work / 'app'} already holds a build")
    sync_source(project)
    archive = work / "run" / "archive"
    if archive.exists():
        shutil.rmtree(archive)
    run_package(work, project, ["-build", "-package", "-archive", f"-archivedirectory={archive}"])
    windows_pkg = archive / "Windows"
    if not (windows_pkg / "OpenLegend" / "Binaries" / "Win64" / "OpenLegend.exe").is_file():
        sys.exit(f"Expected packaged Win64 executable under {windows_pkg}")
    first_dir.mkdir(parents=True)
    shutil.move(str(windows_pkg), str(first_dir / "Windows"))
    shutil.rmtree(archive, ignore_errors=True)
    now_dir.mkdir(parents=True)
    shutil.copytree(first_dir / "Windows", now_dir / "Windows")
    stamp(f"first build ready in {first_dir} and {now_dir}")


def do_cpp(work: Path, project: Path) -> None:
    sync_source(project)
    compile_target(work, project, "OpenLegend")
    built = project / "Binaries" / "Win64" / "OpenLegend.exe"
    dst = work / "app" / "now" / "Windows" / "OpenLegend" / "Binaries" / "Win64" / "OpenLegend.exe"
    if not built.is_file():
        sys.exit(f"Missing compiled binary: {built}")
    shutil.copy2(built, dst)
    stamp(f"program placed in {dst}")


def do_editor(work: Path, project: Path) -> None:
    sync_source(project)
    compile_target(work, project, "OpenLegendEditor")
    stamp("editor module compiled")


def do_cook(work: Path, project: Path) -> None:
    sync_source(project)
    run_package(work, project, ["-skipbuild", "-cookincremental"])
    place_paks(work, project)


def do_recook(work: Path, project: Path) -> None:
    """Fast cook + IoStore repack reusing PakCommands.txt and IoStoreCommands.txt from `first`/`cook`."""
    packed_file = work / "run" / "packed-assets"
    if not packed_file.is_file() or asset_list_hash(project) != packed_file.read_text(encoding="utf-8").strip():
        sys.exit("Assets were added or removed since the last full cook; run: win_build.py cook")

    env = vs_environment(work)
    ed = ENGINE_ROOT / "Engine" / "Binaries" / "Win64"
    cooked = project / "Saved" / "Cooked" / "Windows"
    staged_paks = project / "Saved" / "StagedBuilds" / "Windows" / "OpenLegend" / "Content" / "Paks"
    uat_logs = work / "uat" / "Logs"
    pak_cmds = uat_logs / "PakCommands.txt"
    io_cmds = uat_logs / "IoStoreCommands.txt"
    if not (pak_cmds.is_file() and io_cmds.is_file()):
        stamp("PakCommands.txt/IoStoreCommands.txt not found; falling back to incremental UAT cook")
        run_package(work, project, ["-skipbuild", "-cookincremental"])
        place_paks(work, project)
        return

    recook_out = work / "logs" / "recook.out"
    recook_log = work / "logs" / "recook.log"
    with recook_out.open("wb") as out:
        code = subprocess.run(
            [
                str(ed / "UnrealEditor-Cmd.exe"), str(project / "OpenLegend.uproject"),
                "-run=Cook", "-Map=/Engine/Maps/Entry", "-TargetPlatform=Windows",
                "-unversioned", "-iterate", "-fileopenlog",
                f"-abslog={recook_log}", "-stdout", "-CrashForUAT", "-unattended", "-NoLogTimes",
            ],
            env=env, stdout=out, stderr=subprocess.STDOUT, timeout=3600,
        ).returncode
    if code:
        print_log_errors(recook_out)
        sys.exit(f"Incremental cook failed (exit {code}); see {recook_out}")
    stamp("cooked")

    # UnrealPak refuses to overwrite an existing pak/utoc container.
    staged_paks.mkdir(parents=True, exist_ok=True)
    for old in staged_paks.glob("*"):
        if old.is_file():
            old.unlink()

    common = [
        f"-cryptokeys={cooked / 'OpenLegend' / 'Metadata' / 'Crypto.json'}",
        "-unattended", "-patchpaddingalign=2048",
        "-compressionformats=Oodle", "-compresslevel=4", "-compressmethod=Kraken",
        f"-ProjectStore={cooked / 'ue.projectstore'}", "-platform=Windows",
    ]
    uproject = str(project / "OpenLegend.uproject")
    repack_out = work / "logs" / "repack.out"
    with repack_out.open("wb") as out:
        steps = [
            [str(ed / "UnrealPak.exe"), uproject, "IoStore", "-StartZenServerForStage",
             f"-SponsorProcessID={os.getpid()}", f"-ProjectStore={cooked / 'ue.projectstore'}", "-unattended"],
            [str(ed / "UnrealPak.exe"), uproject, *common, f"-CreateMultiple={pak_cmds}"],
            [str(ed / "UnrealPak.exe"), uproject, uproject,
             f"-CreateGlobalContainer={staged_paks / 'global.utoc'}",
             f"-CookedDirectory={cooked}", f"-Commands={io_cmds}", *common,
             "-compressionMinBytesSaved=1024", "-compressionMinPercentSaved=5",
             "-WriteBackMetadataToAssetRegistry=Disabled"],
        ]
        for cmd in steps:
            rc = subprocess.run(cmd, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=1800).returncode
            if rc:
                print_log_errors(repack_out)
                sys.exit(f"Repack failed (exit {rc}); see {repack_out}")
    stamp("packed")
    place_paks(work, project)


def do_art(work: Path, project: Path, groups: list[str]) -> None:
    if not groups:
        sys.exit("Specify one or more art groups (all | terrain trunk canopy weather plants reveal fire).")
    sync_source(project)
    env = vs_environment(work)
    subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(KIT / "regenerate_art.py"), *groups],
        env=env, check=True, timeout=5400,
    )
    stamp("materials remade")
    do_recook(work, project)


def main() -> None:
    work = work_dir()
    project = work / "stage" / "project"
    if not (work / "stage" / "receipt.json").is_file():
        sys.exit(f"Run win_setup.py stage first: nothing is staged in {work / 'stage'}")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "first":
        room(work, 15)
        do_first(work, project)
    elif cmd == "cpp":
        room(work, 10)
        do_cpp(work, project)
    elif cmd == "editor":
        room(work, 10)
        do_editor(work, project)
    elif cmd == "cook":
        room(work, 10)
        do_cook(work, project)
    elif cmd == "art":
        room(work, 10)
        do_art(work, project, sys.argv[2:])
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
