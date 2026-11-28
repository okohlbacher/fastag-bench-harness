#!/bin/bash
# Runtime rerun 1.16.4 vs 1.16.5 on data (output/tabb-pepxml/RUNTIME-1.16.5.md), run on data in the background:
#   tools/rt165/run.sh CHAIN STEP ...
#   STEP = BENCH:BACKEND:REP   one timed whole-set run (one at a time)
#        | warm:BENCH          read that benchmark's inputs into the page cache first (logs warm.<BENCH>.t0/t1)
# Per run, as tools/placement/run.sh: a leftover tasks root of the backend is renamed aside (.stale.<time>; nothing is
# deleted), the workers are started (bench.py run), t0/t1 bracket start .. last worker gone, and the finished tasks root
# is renamed to <tasks>.<BENCH>.<REP>. cpusample.py records node, own and other users' CPU, load and memory every 10 s
# (<BENCH>.<BACKEND>.<REP>.cpu). DONE-<CHAIN> at the end.
R=/ceph/ibmi/abi/oliver/fastag-bench; L=$R/logs/rt165; mkdir -p $L; CHAIN=$1; shift
for step in "$@"; do
  if [ "${step%%:*}" = warm ]; then
    B=${step#warm:}; P=$L/warm.$B
    python3 -I -c "
import sys; sys.path.insert(0, '$R/code'); import bench
cfg = bench.load_config('$R/code/config.yaml'); b = bench.backend_cfg(cfg, 'rt-28x8')
for t in bench.make_plan(cfg, bench.load_benchmark(cfg, '$B'))[0]: print(bench.input_path(b, t))" | sort -u > $P.list
    date +%s > $P.t0; xargs -a $P.list -d '\n' -P 32 -n 4 cat > /dev/null; date +%s > $P.t1
    continue
  fi
  IFS=: read B K REP <<< "$step"; P=$L/$B.$K.$REP
  T=$(python3 -I -c "import yaml;print(yaml.safe_load(open('$R/code/config.yaml'))['backends']['$K']['tasks'])")
  if [ -d "$T" ] && [ -n "$(ls -A $T 2>/dev/null)" ]; then mv "$T" "$T.stale.$(date +%s)"; fi
  python3 -I $R/code/tools/rt165/cpusample.py $P.cpu 10 & SP=$!
  date +%s > $P.t0
  (cd $R && python3 -I code/bench.py --config code/config.yaml run $B --backend $K > $P.run.log 2>&1)
  PLAN=$(sed -n 's/^plan \(.*\.json\):.*/\1/p' $P.run.log)
  sleep 5
  while pgrep -u kohlbach -f "[w]orker $PLAN --backend $K" > /dev/null; do sleep 5; done
  date +%s > $P.t1
  kill $SP
  mv "$T" "$T.$B.$REP"
done
touch $L/DONE-$CHAIN
