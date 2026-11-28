#!/bin/bash
# the art drawn as the machines read it, all pictures on one canvas (D60-D62); each act in three pieces (memory)
cd "$(dirname "$0")/../../.."
B=projects/collider; P=3
for k in "$@"; do
  kk=$(printf %02d $k); out=$B/film/act_$kk.mp4
  [ -f "$out.json" ] && continue
  : > $B/film/pieces_$kk.txt
  for j in $(seq 0 $((P-1))); do
    h=$B/film/act_${kk}_p$j.mp4
    [ -f "$h.json" ] || python3 -m pawne_engine.queues.film --record $B/queue_run/record.json --art $B/pictures/art_1.jpg $B/pictures/art_2.jpg $B/pictures/art_3.jpg --structures $B/structures/page_{1,2,3,4,5,6}.json --acts 12 --act $k --part $j --parts $P --fps 10 --town $B/government/sim_source --main-street $B/government/build10/upstream/pawnee/main_street.json --look machines --canvas one --out $h || exit 1
    echo "file 'act_${kk}_p$j.mp4'" >> $B/film/pieces_$kk.txt
  done
  ffmpeg -v error -y -f concat -safe 0 -i $B/film/pieces_$kk.txt -c copy $out && cp $B/film/act_${kk}_p$((P-1)).mp4.json $out.json
done
echo ALLDONE
