#!/bin/zsh
# A throwaway copy of the starting world for pictures and timings, in its own local database. It never touches a real save.
#   world.sh start     prepare it (about a minute on a quiet Mac)
#   world.sh stop      drop its database and files. Always finish with this.
# Takes and timings share one world. Its clock moves on while a client is in it, so start a fresh one for a comparison
# that depends on the time of day or on where animals and people are.
source ${0:A:h}/env.sh; set -eu
P=$WORK/run/world.in N=$WORK/worlds/look LOG=$L/world.log
case ${1:-} in
  start)
    [ ! -e $P ] || { echo "A world is already prepared. Use it, or: world.sh stop"; exit 1; }
    mkfifo $P; exec 3<>$P; cd $REPO
    export OPENLEGEND_FIXTURE_ADMIN_URL=postgresql://127.0.0.1/postgres OPENLEGEND_FIXTURE_DATABASE_PREFIX=ol_look_
    export OPENLEGEND_FIXTURE_ARTWORK_SOURCE_URL=postgresql://127.0.0.1/$CATALOG
    nohup pnpm exec tsx scripts/unreal-disposable-world.ts $N $WORK/language --main <&3 > $LOG 2>&1 & W=$!
    for i in {1..600}; do
      grep -q "^Serve the release" $LOG && { grep "^Prepared" $LOG; exit 0; }
      kill -0 $W 2>/dev/null || { tail -5 $LOG; rm -rf $P $N; exit 1; }
      sleep 1; done
    echo "Not ready after 10 minutes; see $LOG"; exit 1 ;;
  stop)
    [ -e $P ] || { echo "No world is prepared"; exit 0; }
    D=$(sed -n 's/^Prepared world .* in database \(.*\)\.$/\1/p' $LOG)
    # Write to the pipe only if its reader still runs: otherwise this would wait forever.
    if pgrep -f "unreal-disposable-world.ts $N " > /dev/null; then echo q > $P; fi
    for i in {1..60}; do pgrep -f "unreal-disposable-world.ts $N " > /dev/null || break; sleep 1; done
    psql postgresql://127.0.0.1/postgres -qAtc "drop database if exists \"$D\"" 2>/dev/null
    rm -rf $P $N; echo "World stopped, database $D dropped" ;;
  *) sed -n 2,6p $0; exit 2 ;;
esac
