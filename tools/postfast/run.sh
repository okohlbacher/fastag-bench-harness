#!/bin/bash
# Post-step speed-up, throughput on data (output/perf-exp/PLACEMENT.md "After the post-step change"), run on data in
# the background from the deployed code-postfast copy:
#   code-postfast/tools/postfast/run.sh CHAIN STEP ...
#   STEP = BENCH:BACKEND:REP   one timed whole-set run (one at a time); pf-* backends run code-postfast, pb-* code-postbefore
#        | warm:BENCH          read that benchmark's inputs into the page cache first (logs warm.<BENCH>.t0/t1)
# As tools/rt165/run.sh: a leftover tasks root of the backend is renamed aside (.stale.<time>; nothing is deleted),
# t0/t1 bracket workers started .. last worker gone, cpusample.py samples the node every 10 s, and the finished tasks
# root is renamed to <tasks>.<BENCH>.<REP>. DONE-<CHAIN> at the end.
R=/ceph/ibmi/abi/oliver/fastag-bench; C=$R/code-postfast; L=$R/logs/postfast; mkdir -p $L; CHAIN=$1; shift
for step in "$@"; do
  if [ "${step%%:*}" = warm ]; then
    B=${step#warm:}; P=$L/warm.$B
    python3 -I -c "
import sys; sys.path.insert(0, '$C'); import bench
cfg = bench.load_config('$C/config.yaml'); b = bench.backend_cfg(cfg, 'pf-84x4')
for t in bench.make_plan(cfg, bench.load_benchmark(cfg, '$B'))[0]: print(bench.input_path(b, t))" | sort -u > $P.list
    date +%s > $P.t0; xargs -a $P.list -d '\n' -P 32 -n 4 cat > /dev/null; date +%s > $P.t1
    continue
  fi
  IFS=: read B K REP <<< "$step"; P=$L/$B.$K.$REP
  T=$(python3 -I -c "import yaml;print(yaml.safe_load(open('$C/config.yaml'))['backends']['$K']['tasks'])")
  if [ -d "$T" ] && [ -n "$(ls -A $T 2>/dev/null)" ]; then mv "$T" "$T.stale.$(date +%s)"; fi
  python3 -I $C/tools/rt165/cpusample.py $P.cpu 10 & SP=$!
  date +%s > $P.t0
  (cd $R && python3 -I $C/bench.py --config $C/config.yaml run $B --backend $K > $P.run.log 2>&1)
  PLAN=$(sed -n 's/^plan \(.*\.json\):.*/\1/p' $P.run.log)
  sleep 5
  while pgrep -u kohlbach -f "[w]orker $PLAN --backend $K" > /dev/null; do sleep 5; done
  date +%s > $P.t1
  kill $SP
  mv "$T" "$T.$B.$REP"
done
touch $L/DONE-$CHAIN
