#!/bin/bash
cd "$(dirname "$0")/../../.."
B=projects/collider
for k in $(seq ${FROM:-0} ${TO:-11}); do
  out=$B/film/act_$(printf %02d $k).mp4
  [ -f "$out.json" ] && continue
  python3 -m pawne_engine.queues.film --record $B/queue_run/record.json --art $B/pictures/art_1.jpg $B/pictures/art_2.jpg $B/pictures/art_3.jpg --structures $B/structures/page_{1,2,3,4,5,6}.json --acts 12 --act $k --fps 10 --town $B/government/sim_source --main-street $B/government/build10/upstream/pawnee/main_street.json --likeness 0.9 --colour-likeness 1.0 --shape drawn --out $out || exit 1
done
echo ALLDONE
