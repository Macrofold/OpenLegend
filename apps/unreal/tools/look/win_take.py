"""Take offscreen Windows screenshots or CSV frame timings against the WSL2 test world.

Usage:
  python -X utf8 win_take.py NAME VIEWS [VIEWS2 ...] [--app EXE] [--fps N] [--precache] [--prefs JSON]
  Examples:
    python -X utf8 win_take.py smoke views/smoke.txt
    python -X utf8 win_take.py before views/defects.txt views/bark.txt --app C:\\OpenLegend-look\\app\\first\\...\\OpenLegend.exe

Encoded learnings and invariants (docs/projects/weather-tech-design.md#how-to-change-and-check-the-look):
- Runs the Rust game server in WSL2 Ubuntu on 127.0.0.1:3242 (reached from Windows via WSL2
  localhost forwarding) and always stops it in `finally:`.
- Drives the Windows client strictly through -OpenLegendShowcaseScript with -RenderOffScreen and
  -nosound so it never opens a visible window, takes desktop focus, or injects OS mouse/keyboard input.
- Prepends the exact Mac SETUP sequence (wait_mutable, wait_frames 30, High tier, wait_frames 45)
  and translates `click 1146 145` into `dismiss_intro` (which closes SWorldNotices's "Arriving here"
  card without mouse coordinates).
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from win_env import PORT, default_app, room, run_wsl, wait_for_client_slot, work_dir


def port_busy(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def start_wsl_server(name: str) -> None:
    run_wsl(
        f"""
L="$WSL_WORK/logs"
DB=$(sed -n 's/^Prepared world .* in database \\(.*\\)\\.$/\\1/p' "$L/world.log" 2>/dev/null | tail -1 || true)
[ -e "$WSL_WORK/run/world.in" ] && [ -n "$DB" ] || {{ echo "Prepare a world first: win_world.py start" >&2; exit 1; }}
PIDFILE="$WSL_WORK/run/server-{name}.pid"
LOG="$L/server-{name}.log"
rm -f "$PIDFILE" "$LOG"
nohup env PORT="$OL_LOOK_PORT" OPEN_LEGEND_AUTH_MODE=local OPEN_LEGEND_HOST=127.0.0.1 AI_BUDGET_USD=0 OPEN_LEGEND_GOD_MODE=true \\
  OPEN_LEGEND_DATABASE_URL="postgresql://127.0.0.1:$PGPORT/$DB?sslmode=disable" \\
  OPEN_LEGEND_DATA_DIR="$WSL_WORK/worlds/look" \\
  "$WSL_WORK/cargo/release/openlegend-game-server" serve "$WSL_WORK/worlds/look/release" \\
  > "$LOG" 2>&1 < /dev/null &
S=$!
echo "$S" > "$PIDFILE"
for i in $(seq 1 240); do
  if grep -q "listening on" "$LOG" 2>/dev/null; then
    exit 0
  fi
  if ! kill -0 "$S" 2>/dev/null; then
    echo "Server failed to start:" >&2
    tail -15 "$LOG" >&2
    exit 2
  fi
  sleep 0.5
done
echo "Server timed out starting:" >&2
tail -15 "$LOG" >&2
kill -TERM "$S" 2>/dev/null || true
exit 2
""",
        timeout=180,
    )


def stop_wsl_server(name: str) -> None:
    run_wsl(
        f"""
PIDFILE="$WSL_WORK/run/server-{name}.pid"
if [ -f "$PIDFILE" ]; then
  S=$(cat "$PIDFILE")
  if [ -n "$S" ] && kill -0 "$S" 2>/dev/null; then
    kill -TERM "$S" 2>/dev/null || true
    for i in $(seq 1 40); do
      kill -0 "$S" 2>/dev/null || break
      sleep 0.25
    done
    kill -KILL "$S" 2>/dev/null || true
  fi
  rm -f "$PIDFILE"
fi
""",
        check=False, timeout=60,
    )
    # WSL2 localhost forwarding (wslrelay) can lag slightly behind Linux process exit.
    deadline = time.monotonic() + 10.0
    while port_busy(PORT) and time.monotonic() < deadline:
        time.sleep(0.25)


def translate_views(views_file: Path, out_dir: Path, precache: bool) -> tuple[dict, list[Path], list[tuple[str, Path]]]:
    """Translate a look view file into an OpenLegendShowcase JSON script."""
    steps: list[dict] = [
        {"op": "wait_mutable", "timeoutSec": 60},
        {"op": "wait_frames", "frames": 30},
        {"op": "tier", "highLumen": True},
        {"op": "wait_frames", "frames": 45},
    ]
    expected_shots: list[Path] = []
    expected_csvs: list[tuple[str, Path]] = []

    for raw in views_file.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        op, _, value = line.partition(" ")
        value = value.strip()
        if op == "console":
            steps.append({"op": "console", "command": value})
            # Let one frame process console changes (weather/time/camera) before next command.
            steps.append({"op": "wait_frames", "frames": 2})
        elif op == "wait":
            steps.append({"op": "wait_seconds", "seconds": float(value)})
        elif op == "clean":
            dest = (out_dir / value).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            steps.append({"op": "screenshot", "path": dest.as_posix(), "showUI": False})
            expected_shots.append(dest)
        elif op == "frame":
            dest = (out_dir / value).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            steps.append({"op": "screenshot", "path": dest.as_posix(), "showUI": True})
            expected_shots.append(dest)
        elif op == "click":
            # In all look views, `click 1146 145` closes the "Arriving here" floating introduction card.
            if value == "1146 145":
                steps.append({"op": "dismiss_intro"})
            else:
                raise ValueError(f"Unsupported click coordinates without mouse driver: {line!r}")
        elif op == "measure":
            sec_str, rel_path = value.split(" ", 1)
            dest = (out_dir / rel_path.strip()).resolve()
            csv_name = dest.name
            steps.append({"op": "console", "command": f"csvprofile startfile={csv_name}\ncsvprofile start"})
            steps.append({"op": "wait_seconds", "seconds": float(sec_str)})
            steps.append({"op": "console", "command": "csvprofile stop"})
            steps.append({"op": "wait_seconds", "seconds": 1.5})
            expected_csvs.append((csv_name, dest))
        elif op == "quit":
            steps.append({"op": "quit"})
        else:
            raise ValueError(f"Unsupported view operation on Windows: {line!r}")

    if not steps or steps[-1].get("op") != "quit":
        steps.append({"op": "quit"})

    script = {
        "startupTimeoutSec": 360 if precache else 180,
        "steps": steps,
    }
    return script, expected_shots, expected_csvs


def run_one_view(
    exe: Path, views_file: Path, out_dir: Path, log_dest: Path, *,
    fps: int, precache: bool, prefs: str | None, width: int, height: int, timeout_sec: int,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    script, expected_shots, expected_csvs = translate_views(views_file, out_dir, precache)
    with tempfile.TemporaryDirectory(prefix="ol-win-") as tmp_str:
        profile = Path(tmp_str)
        if prefs:
            (profile / "Saved").mkdir(parents=True, exist_ok=True)
            (profile / "Saved" / "OpenLegendPreferences.json").write_text(prefs, encoding="utf-8")
        receipt = profile / "receipt.json"
        script["receipt"] = receipt.as_posix()
        script_path = profile / "script.json"
        script_path.write_text(json.dumps(script, indent=2), encoding="utf-8")
        game_log = profile / "game.log"

        cmd = [
            str(exe),
            "-windowed", f"-ResX={width}", f"-ResY={height}", "-ForceRes",
            "-RenderOffScreen", "-nosound", "-nosplash", "-unattended", "-nocrashreports", "-nohighdpi",
            f"-ExecCmds=t.MaxFPS {fps},r.ScreenPercentage 100",
            f"-UserDir={profile.as_posix()}",
            f"-abslog={game_log.as_posix()}",
            f"-OpenLegendOrigin=http://127.0.0.1:{PORT}",
            "-OpenLegendWorld=ue-preview",
            f"-OpenLegendShowcaseScript={script_path.as_posix()}",
        ]
        if not precache:
            cmd.append("-ini:Engine:[SystemSettings]:r.PSOPrecaching=0")

        wait_for_client_slot()
        t0 = time.monotonic()
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            rc = proc.wait(timeout=timeout_sec)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            if game_log.is_file():
                shutil.copy2(game_log, log_dest)
            raise RuntimeError(f"Client timed out after {timeout_sec}s on {views_file.name}; see {log_dest}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if game_log.is_file():
                log_dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(game_log, log_dest)

        elapsed = time.monotonic() - t0
        if rc != 0:
            raise RuntimeError(f"Client exited with code {rc} after {elapsed:.1f}s; see {log_dest}")
        if not receipt.is_file():
            raise RuntimeError(f"Client wrote no showcase receipt after {elapsed:.1f}s; see {log_dest}")
        rec = json.loads(receipt.read_text(encoding="utf-8"))
        if not rec.get("ok"):
            raise RuntimeError(f"Showcase failed: {rec.get('error', 'unknown')}; see {log_dest}")

        missing_shots = [p for p in expected_shots if not p.is_file() or p.stat().st_size == 0]
        if missing_shots:
            raise RuntimeError(f"Missing or empty screenshots: {[str(p) for p in missing_shots]}")

        for csv_name, dest in expected_csvs:
            found = sorted(
                (p for p in profile.rglob(csv_name) if p.is_file() and p.stat().st_size > 0),
                key=lambda p: p.stat().st_mtime, reverse=True,
            )
            if not found:
                # Some UE builds save CSV profiles under the packaged project's own Saved/Profiling/CSV.
                pkg_saved = exe.parents[2] / "Saved" / "Profiling" / "CSV"
                if pkg_saved.is_dir():
                    found = sorted(
                        (p for p in pkg_saved.rglob(csv_name) if p.is_file() and p.stat().st_size > 0),
                        key=lambda p: p.stat().st_mtime, reverse=True,
                    )
            if not found:
                raise RuntimeError(f"Engine wrote no CSV timing file {csv_name}; see {log_dest}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(found[0], dest)

        print(f"ok {views_file.name}: {len(expected_shots)} shots, {len(expected_csvs)} csvs in {elapsed:.1f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="New output folder name inside WORK/frames")
    parser.add_argument("views", nargs="+", type=Path, help="One or more view files (e.g. views/defects.txt views/bark.txt)")
    parser.add_argument("--app", type=Path, help="Path to OpenLegend.exe (defaults to WORK/app/now/.../OpenLegend.exe)")
    parser.add_argument("--fps", type=int, default=int(os.environ.get("FPS", "15")))
    parser.add_argument("--precache", action="store_true", default=bool(os.environ.get("PRECACHE")))
    parser.add_argument("--prefs", default=os.environ.get("PREFS"))
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--reuse-server", action="store_true", help="Attach to an already running local server on PORT")
    args = parser.parse_args()

    work = work_dir()
    room(work, 8)
    exe = (args.app or default_app(work)).resolve()
    if not exe.is_file():
        sys.exit(f"Missing Windows client executable: {exe}")
    out_root = work / "frames" / args.name
    if out_root.exists():
        sys.exit(f"{out_root} already exists; use a new name")
    view_files = [v.resolve(strict=True) for v in args.views]

    if not args.reuse_server and port_busy(PORT):
        sys.exit(f"Port {PORT} is already busy")

    out_root.mkdir(parents=True)
    if not args.reuse_server:
        start_wsl_server(args.name)
    try:
        multi = len(view_files) > 1
        for vf in view_files:
            sub_out = (out_root / vf.stem) if multi else out_root
            log_name = f"client-{args.name}-{vf.stem}.log" if multi else f"client-{args.name}.log"
            run_one_view(
                exe, vf, sub_out, work / "logs" / log_name,
                fps=args.fps, precache=args.precache, prefs=args.prefs,
                width=args.width, height=args.height, timeout_sec=args.timeout,
            )
    finally:
        if not args.reuse_server:
            stop_wsl_server(args.name)


if __name__ == "__main__":
    main()
