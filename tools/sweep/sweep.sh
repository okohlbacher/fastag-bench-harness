#!/bin/bash
# Thread-count sweep for tagyield-census-cptac on data: each config runs the real pending tasks for W seconds,
# then its workers are stopped with SIGTERM (in-flight tasks are discarded, finished ones stay).
R=/ceph/ibmi/abi/oliver/fastag-bench; L=$R/logs/sweep-cptac; mkdir -p $L; W=${W:-300}
PAT="[w]orker $R/plans/tagyield-census-cptac-5d4221563f82"
for cfg in 7x32 14x16 28x8 56x4 112x2; do
  date +%s > $L/$cfg.t0
  (cd $R && python3 -I code/bench.py --config code/config.yaml run tagyield-census-cptac --backend sweep-$cfg > $L/$cfg.run.log 2>&1)
  end=$(( $(cat $L/$cfg.t0) + W ))
  while [ $(date +%s) -lt $end ]; do
    echo "$(date +%s) $(free -g | awk '/Mem:/{print $3, $7}') $(free -g | awk '/Swap:/{print $3}') $(cut -d' ' -f1 /proc/loadavg)" >> $L/$cfg.mem
    sleep 20
  done
  date +%s > $L/$cfg.t1
  pkill -TERM -u kohlbach -f "$PAT"
  while pgrep -u kohlbach -f "$PAT" > /dev/null; do sleep 2; done
  date +%s > $L/$cfg.t2
done
touch $L/DONE
