#!/bin/sh
# Own only this desktop launch's local Rust process. Closing the game drains
# its saves and ends this spending session; activating the window keeps it.
set -eu

if [ "$#" -ne 4 ]; then
    printf '%s\n' 'Usage: play-local-mac.sh APP REVIEWED_RELEASE SERVER WORLD' >&2
    exit 2
fi

app=$1
release=$2
binary=$3
world=$4
repo=$(CDPATH= cd "$(dirname "$0")/../../.." && pwd)
export OPEN_LEGEND_AUTH_MODE=local OPEN_LEGEND_HOST=127.0.0.1
export AI_BUDGET_USD=${AI_BUDGET_USD:-10}
# Use the local game only. The shared dotenv file may also configure a
# separate creator listener with a different origin and MCP authority.
export OPEN_LEGEND_STARTUP_MODE=ordinary OPEN_LEGEND_PUBLIC_ORIGIN=
export OPEN_LEGEND_MCP_WRITES=false OPEN_LEGEND_MCP_TOKEN_SHA256= OPEN_LEGEND_MCP_WORLD_ID=
export OPEN_LEGEND_MCP_EXPIRES_AT= OPEN_LEGEND_MCP_HOSTS=
: "${OPEN_LEGEND_DATABASE_URL:?Set the local world database}"
: "${OPEN_LEGEND_DATA_DIR:?Set the local world data directory}"
: "${PORT:?Set the local game port}"
origin="http://127.0.0.1:$PORT"

if /bin/ps -axo comm= | /usr/bin/grep -Fqx "$app/Contents/MacOS/OpenLegend"; then
    exec /usr/bin/open -a "$app"
fi

session_status() {
    /usr/bin/curl --silent --max-time 1 --output /dev/null --write-out '%{http_code}' "$origin/api/session" || true
}
if [ "$(session_status)" != 000 ]; then
    printf '%s\n' "A server already answers at $origin. Stop that local game before launching this one." >&2
    exit 1
fi

log="$OPEN_LEGEND_DATA_DIR/desktop-server.log"
mkdir -p "$OPEN_LEGEND_DATA_DIR"
node --env-file-if-exists="$repo/.env" "$repo/scripts/dev-rust-game-server.mjs" "$release" "$binary" >"$log" 2>&1 &
server=$!
stop_server() {
    kill -TERM "$server" 2>/dev/null || true
    wait "$server" 2>/dev/null || true
}
trap stop_server EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

attempt=0
until [ "$(session_status)" = 401 ]; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 120 ] || ! kill -0 "$server" 2>/dev/null; then
        printf '%s\n' "The local game could not start. See $log." >&2
        exit 1
    fi
    sleep 0.25
done

/usr/bin/open -W -n -a "$app" --args -windowed -ResX=1280 -ResY=800 "-OpenLegendOrigin=$origin" "-OpenLegendWorld=$world"
