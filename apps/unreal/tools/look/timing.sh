#!/bin/zsh
# Graphics cost of one build: each kind of weather between two clear spells, all in one session, so other work on the Mac
# affects both sides alike. Prints milliseconds and keeps the files in $WORK/frames/timing-NAME.
#   timing.sh NAME APP [ROUNDS]     ROUNDS defaults to 3, about 7 minutes after the world shows
# Prepare a world first (world.sh start). Time the build before a change and the build after it back to back, in the same
# world. Compare their clear spells too: a dry day must not get dearer either. Numbers from another computer do not compare.
# It waits until the Mac is calm. MOST_LOAD is that limit, twice the number of cores unless set.
source ${0:A:h}/env.sh; set -eu
[ -n "${2:-}" ] || { sed -n 2,7p $0; exit 2; }
NAME=timing-$1 ROUNDS=${3:-3} STEPS=$WORK/run/timing-$1.txt n=0
typeset -A LOOK=(
  downpour   "cloud=1 rain=1 storm=1 groundWet=1 wind=9 gust=.6 sight=.85"
  blizzard   "cloud=1 snow=1 temperature=-6 snowCentimetres=12 wind=15 gust=.8 sight=.45"
  lying_snow "cloud=.5 temperature=-4 snowCentimetres=26 wind=2"
  wet_sun    "cloud=.15 groundWet=1 wind=2")
KINDS=(downpour blizzard lying_snow wet_sun)
{ echo "console DisableAllScreenMessages"; echo "click 1146 145"
  # The first round only warms up: it makes every graphics pipeline once.
  for k in $KINDS; do echo "console ol.Weather off $LOOK[$k]"; echo "wait 12"; done
  echo "console ol.Weather off"; echo "wait 12"
  for k in $KINDS; do for r in {0..$ROUNDS}; do
    if (( r > 0 )); then
      echo "console ol.Weather off $LOOK[$k]"; echo "wait 5"
      printf 'measure 6 %02d_%s_%d.csv\n' $n $k $r; n=$((n+1))
      (( r > 1 )) || echo "clean view_$k.png"
    fi
    echo "console ol.Weather off"; echo "wait 5"
    printf 'measure 6 %02d_clear_%s_%d.csv\n' $n $k $r; n=$((n+1))
  done; done
  echo quit; } > $STEPS
LIMIT=${MOST_LOAD:-$(( CORES * 2 ))}
for i in {1..240}; do l=$(sysctl -n vm.loadavg | awk '{print $2}')
  awk "BEGIN{exit !($l<$LIMIT)}" && break; (( i < 240 )) || { echo "still busy after 40 minutes: load $l"; exit 3; }; sleep 10; done
echo "load $l, timing $2"
FPS=0 PRECACHE=1 $KIT/take.sh $NAME $STEPS $2
python3 -B $KIT/gpu_cost.py $WORK/frames/$NAME | tee $WORK/frames/$NAME/result.txt
