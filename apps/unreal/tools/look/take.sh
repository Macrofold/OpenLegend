#!/bin/zsh
# Take one set of pictures, films or timings in the background: serve the world, run the client, stop both.
#   take.sh NAME VIEWS [APP]      e.g. take.sh before-weather views/weather.txt $WORK/app/first/OpenLegend.app
#   Everything lands in $WORK/frames/NAME. NAME must be new. APP defaults to $WORK/app/now/OpenLegend.app.
#   VIEWS is a file of operations for client.py. FPS=0 lifts the client's 15 pictures a second, for timings.
# Pictures match between builds only with the same VIEWS file: the flowing water, wind and flakes still differ a little.
source ${0:A:h}/env.sh; set -eu; setopt NO_BG_NICE PIPE_FAIL
[ -n "${2:-}" ] || { sed -n 2,6p $0; exit 2; }
OUT=$WORK/frames/$1 VIEWS=${2:A} APP=${3:-$APP} PORT=3242; APP=${APP:A}
DB=$(sed -n 's/^Prepared world .* in database \(.*\)\.$/\1/p' $L/world.log 2>/dev/null) || true
[ -e $WORK/run/world.in ] && [ -n "$DB" ] || { echo "Prepare a world first: world.sh start"; exit 1; }
[ ! -e $OUT ] || { echo "$OUT already exists; use a new name"; exit 1; }
[ -z "$(lsof -nP -tiTCP:$PORT -sTCP:LISTEN)" ] || { echo "Port $PORT is busy"; exit 1; }
room 8; mkdir -p $OUT
env PORT=$PORT OPEN_LEGEND_AUTH_MODE=local OPEN_LEGEND_HOST=127.0.0.1 AI_BUDGET_USD=0 OPEN_LEGEND_GOD_MODE=true \
  OPEN_LEGEND_DATABASE_URL="postgresql://127.0.0.1/$DB?sslmode=disable" OPEN_LEGEND_DATA_DIR=$WORK/worlds/look \
  $SERVER serve $WORK/worlds/look/release > $L/server-$1.log 2>&1 & S=$!
trap 'kill -TERM $S 2>/dev/null || true; wait $S || true' EXIT
for i in {1..600}; do
  grep -q "listening on" $L/server-$1.log && break
  # E57014 here means a database step passed the server's 5 second limit. That happens on a busy Mac: just try again.
  kill -0 $S 2>/dev/null && (( i < 600 )) || { echo "The server did not start:"; tail -5 $L/server-$1.log; exit 2; }
  sleep .5; done
C=0; (cd $OUT && python3 -u -B $KIT/client.py $APP $VIEWS $OUT $PORT) > $L/client-$1.log 2>&1 || C=$?
echo "take $1 exit $C, load $(sysctl -n vm.loadavg)" | tee $OUT/take.txt
(( C == 0 )) || tail -3 $L/client-$1.log
exit $C
