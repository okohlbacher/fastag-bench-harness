#!/bin/bash
R=/ceph/ibmi/abi/oliver/fastag-bench; L=$R/logs/sweepb-cptac; mkdir -p $L; W=${W:-300}
for cfg in 112x2 56x4 28x8; do
  date +%s > $L/$cfg.t0
  (cd $R && python3 -I code/bench.py --config code/config.yaml run tagyield-census-cptac-sweep --backend sweepb-$cfg > $L/$cfg.run.log 2>&1)
  PAT="[w]orker $R/plans/tagyield-census-cptac-sweep-"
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
