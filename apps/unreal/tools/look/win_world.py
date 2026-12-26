"""Start or stop a throwaway Open Legend test world in WSL2 Ubuntu for Windows captures and timings.

Usage:
  python -X utf8 win_world.py start    prepare a fresh --main world in a temporary PostgreSQL DB
  python -X utf8 win_world.py stop     stop the world runner, drop its DB, and remove its folder

Encoded learnings (docs/projects/weather-tech-design.md#how-to-change-and-check-the-look):
- Uses the user-owned PostgreSQL cluster in $WSL_WORK/pgdata on 127.0.0.1:$PGPORT.
- Mirrors world.sh's FIFO lifecycle: writing 'q' cleanly shuts down unreal-disposable-world.ts,
  and explicit DROP DATABASE guarantees no orphaned database remains if the runner exited early.
"""
from __future__ import annotations

import sys

from win_env import run_wsl, work_dir


def start() -> None:
    run_wsl(
        r"""
PGDATA="$WSL_WORK/pgdata"
L="$WSL_WORK/logs"
P="$WSL_WORK/run/world.in"
N="$WSL_WORK/worlds/look"
LOG="$L/world.log"
mkdir -p "$WSL_WORK/run" "$WSL_WORK/worlds" "$L"

if [ ! -f "$PGDATA/PG_VERSION" ]; then
  echo "Private PostgreSQL cluster not initialized in $PGDATA; run win_setup.py ubuntu first." >&2
  exit 1
fi
if ! pg_isready -h 127.0.0.1 -p "$PGPORT" >/dev/null 2>&1; then
  pg_ctl -D "$PGDATA" -l "$L/postgres.log" start
fi

if [ -e "$P" ]; then
  echo "A world is already prepared ($P). Use it, or run: win_world.py stop" >&2
  exit 1
fi
rm -rf "$N"
mkfifo "$P"
exec 3<>"$P"
cd "$WSL_REPO"
export OPENLEGEND_FIXTURE_ADMIN_URL="postgresql://127.0.0.1:$PGPORT/postgres"
export OPENLEGEND_FIXTURE_DATABASE_PREFIX="ol_look_"
export OPENLEGEND_FIXTURE_ARTWORK_SOURCE_URL="postgresql://127.0.0.1:$PGPORT/$CATALOG"
nohup pnpm exec tsx scripts/unreal-disposable-world.ts "$N" "$WSL_WORK/language" --main <&3 > "$LOG" 2>&1 &
W=$!
for i in $(seq 1 600); do
  if grep -q "^Serve the release" "$LOG" 2>/dev/null; then
    grep "^Prepared" "$LOG"
    exit 0
  fi
  if ! kill -0 "$W" 2>/dev/null; then
    tail -20 "$LOG" >&2
    rm -rf "$P" "$N"
    exit 1
  fi
  sleep 1
done
echo "World not ready after 10 minutes; see $LOG" >&2
exit 1
""",
        timeout=660,
    )


def stop() -> None:
    run_wsl(
        r"""
PGDATA="$WSL_WORK/pgdata"
L="$WSL_WORK/logs"
P="$WSL_WORK/run/world.in"
N="$WSL_WORK/worlds/look"
LOG="$L/world.log"
if [ ! -e "$P" ] && [ ! -d "$N" ]; then
  echo "No world is prepared"
  exit 0
fi
D=$(sed -n 's/^Prepared world .* in database \(.*\)\.$/\1/p' "$LOG" 2>/dev/null | tail -1 || true)
if [ -p "$P" ] && pgrep -f "unreal-disposable-world.ts $N " >/dev/null 2>&1; then
  echo q > "$P" || true
  for i in $(seq 1 60); do
    pgrep -f "unreal-disposable-world.ts $N " >/dev/null 2>&1 || break
    sleep 1
  done
fi
pkill -f "unreal-disposable-world.ts $N " 2>/dev/null || true
if [ -n "$D" ] && pg_isready -h 127.0.0.1 -p "$PGPORT" >/dev/null 2>&1; then
  psql -w "postgresql://127.0.0.1:$PGPORT/postgres" -qAtc "select pg_terminate_backend(pid) from pg_stat_activity where datname = '$D' and pid <> pg_backend_pid()" >/dev/null 2>&1 || true
  psql -w "postgresql://127.0.0.1:$PGPORT/postgres" -qAtc "drop database if exists \"$D\"" 2>/dev/null || true
fi
rm -rf "$P" "$N"
echo "World stopped, database ${D:-<none>} dropped"
""",
        timeout=120,
    )


def main() -> None:
    work_dir()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "start":
        start()
    elif cmd == "stop":
        stop()
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
