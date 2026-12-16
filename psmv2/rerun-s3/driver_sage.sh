#!/bin/bash
# Node-side driver (bounded): run the sage step on what has arrived, until both fetch passes are done and a pass
# after them has run. At most 40 rounds.
B=/scratch/kohlbach/w1216-psm-v2
for i in $(seq 1 40); do
  done_flags=0; [ -e $B/downloads/FETCH_DONE ] && [ -e $B/downloads/FETCH_REV_DONE ] && done_flags=1
  echo "round $i $(date +%H:%M) flags=$done_flags"
  bash $B/code/rerun-s3/rerun_s3.sh sage
  [ $done_flags = 1 ] && break
  sleep 300
done
echo DRIVER-SAGE-DONE
