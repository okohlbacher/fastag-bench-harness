#!/bin/bash
# Kuster PXD000865 tag-yield runs on data (output/tabb-pepxml/KUSTER-PXD000865.md), started under waitcheck.sh:
#   tools/kuster/run.sh CHAIN BENCH:BACKEND ...
# One whole-set run per step, one at a time: t0/t1 bracket `bench.py run` .. last worker of that plan gone; the CPU
# sampler of tools/rt165 records node, own and other users' CPU, load and memory every 10 s (<BENCH>.<BACKEND>.cpu).
# Unlike tools/rt165/run.sh the tasks root is not renamed: finished tasks stay where `bench.py evaluate` finds them.
# Writes DONE-<CHAIN> at the end; exits non-zero if any task of a step is not done.
R=/ceph/ibmi/abi/oliver/fastag-bench; L=$R/logs/kuster; mkdir -p $L; CHAIN=$1; shift; rc=0
for step in "$@"; do
  IFS=: read B K <<< "$step"; P=$L/$B.$K
  python3 -I $R/code/tools/rt165/cpusample.py $P.cpu 10 & SP=$!
  date +%s > $P.t0
  (cd $R && python3 -I code/bench.py --config code/config.yaml run $B --backend $K > $P.run.log 2>&1)
  PLAN=$(sed -n 's/^plan \(.*\.json\):.*/\1/p' $P.run.log)
  sleep 5
  while [ -n "$PLAN" ] && pgrep -u "$USER" -f "[w]orker $PLAN --backend $K" > /dev/null; do sleep 5; done
  date +%s > $P.t1
  kill $SP
  (cd $R && python3 -I code/bench.py --config code/config.yaml status $B --backend $K) > $P.status 2>&1
  grep -q "pending 0, failed 0" $P.status || rc=1
done
touch $L/DONE-$CHAIN
exit $rc
