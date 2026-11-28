#!/bin/bash
# render the given acts in two halves each (memory), then join each act's halves into act_KK.mp4
cd "$(dirname "$0")/../../.."
B=projects/collider
for k in "$@"; do
  kk=$(printf %02d $k); out=$B/film/act_$kk.mp4
  [ -f "$out.json" ] && continue
  for j in 0 1; do
    h=$B/film/act_${kk}_h$j.mp4
    [ -f "$h.json" ] && continue
    python3 -m pawne_engine.queues.film --record $B/queue_run/record.json --art $B/pictures/art_1.jpg $B/pictures/art_2.jpg $B/pictures/art_3.jpg --structures $B/structures/page_{1,2,3,4,5,6}.json --acts 12 --act $k --part $j --parts 2 --fps 10 --town $B/government/sim_source --main-street $B/government/build10/upstream/pawnee/main_street.json --likeness 0.9 --colour-likeness 1.0 --shape drawn --out $h || exit 1
  done
  printf "file '%s'\nfile '%s'\n" act_${kk}_h0.mp4 act_${kk}_h1.mp4 > $B/film/halves_$kk.txt
  ffmpeg -v error -y -f concat -safe 0 -i $B/film/halves_$kk.txt -c copy $out && cp $B/film/act_${kk}_h1.mp4.json $out.json
done
echo ALLDONE
