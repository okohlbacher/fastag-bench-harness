#!/bin/bash
# Clean single-setting timed run: all tagyield-census-cptac tasks on backend cptac-28x8 (own tasks root).
R=/ceph/ibmi/abi/oliver/fastag-bench; L=$R/logs/clean-cptac-28x8; mkdir -p $L
PAT="[w]orker $R/plans/tagyield-census-cptac-5d4221563f82"
date +%s > $L/t0
(cd $R && python3 -I code/bench.py --config code/config.yaml run tagyield-census-cptac --backend cptac-28x8 > $L/run.log 2>&1)
while pgrep -u kohlbach -f "$PAT" > /dev/null; do
  echo "$(date +%s) $(free -g | awk '/Mem:/{print $3, $7}') $(free -g | awk '/Swap:/{print $3}') $(cut -d' ' -f1 /proc/loadavg)" >> $L/mem
  sleep 30
done
date +%s > $L/t1
touch $L/DONE
