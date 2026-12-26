"""Prepare a Windows + WSL2 Ubuntu host to change the Unreal client and photograph the result.

Usage:
  python -X utf8 win_setup.py check     report what is missing, without changing anything
  python -X utf8 win_setup.py ubuntu    packages, language, art catalog, and Rust server in WSL2 Ubuntu
  python -X utf8 win_setup.py stage     import art once into WORK/stage (shared prepare_stage.py)
  python -X utf8 win_setup.py client    build the first complete Win64 Development package in WORK/app/first
  python -X utf8 win_setup.py all       run check, ubuntu, stage, and client in order

Encoded learnings (docs/projects/weather-tech-design.md#how-to-change-and-check-the-look):
- Uses a user-owned PostgreSQL cluster in $WSL_WORK/pgdata on 127.0.0.1:$PGPORT so the system
  PostgreSQL cluster is never modified and no sudo is required.
- Never skips the first build's retention: WORK/app/first remains unmodified as the session Before.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from win_env import (
    ENGINE_ROOT, KIT, PGPORT, REPO, WSL_DISTRO, jobs_count, room, run_wsl, vs_environment,
    vs_toolchain_flags, work_dir,
)


def check(work: Path) -> bool:
    bad = False

    def need(label: str, ok: bool, hint: str) -> None:
        nonlocal bad
        if ok:
            print(f"ok       {label}")
        else:
            print(f"MISSING  {label}: {hint}")
            bad = True

    need("Windows x64", sys.platform == "win32" and os.environ.get("PROCESSOR_ARCHITECTURE", "").upper() == "AMD64",
         "use native x64 Python on Windows")

    bv = ENGINE_ROOT / "Engine" / "Build" / "Build.version"
    ue_ok = False
    if bv.is_file():
        data = json.loads(bv.read_text(encoding="utf-8-sig"))
        ue_ok = (data.get("MajorVersion"), data.get("MinorVersion"), data.get("PatchVersion")) == (5, 9, 0)
    need("Unreal Engine 5.9.0", ue_ok, "install stock UE 5.9.0 or set ENGINE_ROOT")

    env = vs_environment(work)
    try:
        flags = vs_toolchain_flags(env)
        vs_ok = bool(flags)
    except SystemExit:
        vs_ok = False
    need("Visual Studio 2022/2026 x64 + SDK", vs_ok, "install VS 2022 or 2026 Desktop C++ + Windows 10/11 SDK")

    py_ok = sys.version_info >= (3, 11)
    need("Python 3.11+", py_ok, "use native Python 3.11 or newer")

    pkgs_ok = True
    for mod in ("PIL", "numpy", "fontTools", "brotli"):
        try:
            __import__(mod)
        except ImportError:
            pkgs_ok = False
    need("Python packages (Pillow, numpy, fonttools[woff])", pkgs_ok,
         'python -m pip install "fonttools[woff]" Pillow numpy')

    path_val = env.get("PATH") or env.get("Path") or ""
    need("Windows node and pnpm", bool(shutil.which("node", path=path_val) and shutil.which("pnpm", path=path_val)),
         "install Node.js 22 and pnpm 10")

    chrome_ok = any(
        Path(p).is_file() for p in (
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        )
    )
    need("Chrome or Chromium", chrome_ok, "install Chrome or run pnpm exec playwright install chromium")

    free_gb = shutil.disk_usage(work).free // (1024 ** 3)
    need("60 GB free in WORK", (work / "stage").is_dir() or free_gb >= 60, f"only {free_gb} GB free")

    wsl_res = run_wsl(
        r"""
set +e
ok=1
for c in git node pnpm cargo rustc psql pg_ctl initdb aws g++ make bzip2; do
  command -v "$c" >/dev/null 2>&1 || { echo "WSL_MISSING:$c"; ok=0; }
done
aws sts get-caller-identity --profile openlegend --region us-east-2 >/dev/null 2>&1 || { echo "WSL_MISSING:aws-login"; ok=0; }
[ -s "$HOME/.postgresql/rds-global-bundle.pem" ] || { echo "WSL_MISSING:rds-cert"; ok=0; }
[ -d "$WSL_REPO/.git" ] || { echo "WSL_MISSING:wsl-repo"; ok=0; }
exit $(( ok == 1 ? 0 : 1 ))
""",
        check=False, capture=True, timeout=60,
    )
    need(f"WSL2 {WSL_DISTRO} tools, repo, AWS sign-in, RDS cert", wsl_res.returncode == 0,
         (wsl_res.stdout + wsl_res.stderr).strip().replace("\n", "; "))
    return not bad


def ubuntu(work: Path) -> None:
    t0 = time.monotonic()
    jobs = jobs_count()
    run_wsl(
        f"""
L="$WSL_WORK/logs"
PGDATA="$WSL_WORK/pgdata"
PGRUN="$WSL_WORK/pgrun"
mkdir -p "$WSL_WORK"/{{tmp,run,logs,frames,worlds,app,cargo}} "$PGRUN"

if [ ! -f "$PGDATA/PG_VERSION" ]; then
  initdb -D "$PGDATA" -A trust --encoding=UTF8 --no-locale > "$L/pg-init.log" 2>&1
  {{
    echo "listen_addresses = '127.0.0.1'"
    echo "port = $PGPORT"
    echo "unix_socket_directories = '$PGRUN'"
  }} >> "$PGDATA/postgresql.conf"
fi
if ! pg_isready -h 127.0.0.1 -p "$PGPORT" >/dev/null 2>&1; then
  pg_ctl -D "$PGDATA" -l "$L/postgres.log" start
fi

(cd "$WSL_REPO" && pnpm install --frozen-lockfile > "$L/packages.log" 2>&1) || {{ tail -10 "$L/packages.log"; exit 1; }}
echo "ubuntu: packages installed"

if [ ! -f "$WSL_WORK/language/language.json" ]; then
  d="$WSL_WORK/run/language-source"; mkdir -p "$d"
  [ -f "$d/node.tar.xz" ] || curl -sSfL -o "$d/node.tar.xz" https://nodejs.org/dist/v22.23.2/node-v22.23.2.tar.xz
  [ -f "$d/icu.tgz" ] || curl -sSfL -o "$d/icu.tgz" https://github.com/unicode-org/icu/releases/download/release-78.2/icu4c-78.2-sources.tgz
  OPEN_LEGEND_BUILD_JOBS={jobs} bash "$WSL_REPO/scripts/rust-game-server-language.sh" "$d/node.tar.xz" "$d/icu.tgz" "$WSL_WORK/language" > "$L/language.log" 2>&1 || {{ tail -10 "$L/language.log"; exit 1; }}
fi
echo "ubuntu: language ready"

if ! psql -w "postgresql://127.0.0.1:$PGPORT/$CATALOG" -Atc "select 1 from open_legend.asset_revisions limit 1" 2>/dev/null | grep -qx 1; then
  psql -w "postgresql://127.0.0.1:$PGPORT/postgres" -Atc "select 1 from pg_database where datname='$CATALOG'" | grep -q 1 || createdb -h 127.0.0.1 -p "$PGPORT" "$CATALOG"
  (cd "$WSL_REPO" && OPEN_LEGEND_DATABASE_URL="postgresql://127.0.0.1:$PGPORT/$CATALOG" pnpm -s assets sync > "$L/catalog.log" 2>&1) || {{ tail -10 "$L/catalog.log"; exit 1; }}
fi
echo "ubuntu: catalog ready"

(cd "$WSL_REPO/native" && CARGO_TARGET_DIR="$WSL_WORK/cargo" CARGO_BUILD_JOBS={jobs} cargo build --release --locked -p openlegend-game-server --message-format short > "$L/server.log" 2>&1) || {{ grep -E "^error" "$L/server.log" | head -30; exit 1; }}
echo "ubuntu: server ready"
""",
        timeout=3600,
    )
    print(f"[{time.monotonic() - t0:.0f}s] ubuntu ready")


def stage(work: Path) -> None:
    if (work / "stage" / "receipt.json").is_file():
        print("art is already imported in", work / "stage")
        return
    room(work, 15)
    if (work / "stage").exists():
        sys.exit(f"{work / 'stage'} is unfinished. Inspect {work / 'logs' / 'art-import.log'}, remove that folder, and retry.")
    env = vs_environment(work)
    t0 = time.monotonic()
    subprocess.run([sys.executable, "-X", "utf8", "-B", str(KIT / "prepare_stage.py")], env=env, check=True, timeout=7200)
    print(f"[{time.monotonic() - t0:.0f}s] art imported")


def client(work: Path) -> None:
    if (work / "app" / "first").exists():
        print("first build is already ready in", work / "app" / "first")
        return
    room(work, 15)
    subprocess.run([sys.executable, "-X", "utf8", "-B", str(KIT / "win_build.py"), "first"], check=True, timeout=7200)


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    work = work_dir()
    if cmd == "check":
        sys.exit(0 if check(work) else 1)
    elif cmd == "ubuntu":
        ubuntu(work)
    elif cmd == "stage":
        stage(work)
    elif cmd == "client":
        client(work)
    elif cmd == "all":
        if not check(work):
            sys.exit(1)
        ubuntu(work)
        stage(work)
        client(work)
        print(f"ready: the first build is in {work / 'app' / 'first'}")
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
