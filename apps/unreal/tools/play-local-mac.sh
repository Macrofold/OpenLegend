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

window_size=${OPEN_LEGEND_WINDOW_SIZE:-}
if [ -n "$window_size" ]; then
    if ! /bin/expr "x$window_size" : 'x[1-9][0-9]*x[1-9][0-9]*$' >/dev/null; then
        printf '%s\n' 'Set OPEN_LEGEND_WINDOW_SIZE to WIDTHxHEIGHT, for example 960x680.' >&2
        exit 2
    fi
else
    # Unreal takes backing pixels. Leave room for macOS window chrome.
    window_size=$(/usr/bin/osascript -l JavaScript 2>/dev/null <<'JS'
ObjC.import("AppKit");
ObjC.import("CoreGraphics");

function run() {
    const screen = $.NSScreen.screens.firstObject;
    if (screen.isNil()) return "";

    const content = $.NSWindow.contentRectForFrameRectStyleMask(
        screen.visibleFrame, $.NSWindowStyleMaskTitled
    );
    const scale = screen.backingScaleFactor;
    const defaults = $.NSUserDefaults.alloc.initWithSuiteName("org.openlegend.launcher");
    const sizes = defaults.dictionaryForKey("WindowSizesByDisplay");
    let target = [1920, 1080];
    if (!sizes.isNil()) {
        const uuid = $.CGDisplayCreateUUIDFromDisplayID($.CGMainDisplayID());
        const key = ObjC.castRefToObject($.CFUUIDCreateString(null, uuid));
        const value = ObjC.unwrap(sizes.objectForKey(key));
        if (typeof value === "string" && /^[1-9]\d*x[1-9]\d*$/.test(value)) {
            target = value.split("x").map(Number);
        }
    }
    const width = Math.min(target[0], Math.floor(content.size.width * scale));
    const height = Math.min(target[1], Math.floor(content.size.height * scale));
    return width > 0 && height > 0 ? `${width}x${height}` : "";
}
JS
    ) || window_size=
    # If no display size could be read, let Unreal fit the requested size.
    window_size=${window_size:-1920x1080}
fi

set -- -windowed "-ResX=${window_size%x*}" "-ResY=${window_size#*x}" \
    "-OpenLegendOrigin=$origin" "-OpenLegendWorld=$world"
if /bin/ps -axo comm= | /usr/bin/grep -Fqx "$app/Contents/MacOS/OpenLegend"; then
    # Keep the launch settings if the existing instance closes before open runs.
    exec /usr/bin/open -a "$app" --args "$@"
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

/usr/bin/open -W -n -a "$app" --args "$@"
