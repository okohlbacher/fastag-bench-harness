#!/bin/bash
# Placement experiment driver (output/perf-exp/PLACEMENT.md), run on data in the background:
#   tools/placement/run.sh REP BENCH:BACKEND ...
# For each pair, one at a time: a leftover tasks root of that backend is renamed aside (.stale.<time>; nothing is
# deleted), the plan's workers are started (bench.py run), node memory/load are sampled every 10 s until the workers are
# gone, and 40 s in, the placement of three running FASTag processes is recorded (CPU/memory masks, per-thread affinity
# and last CPU, numastat). The finished tasks root is renamed to <tasks>.<BENCH>.<REP>. Logs: logs/placement/<BENCH>.<BACKEND>.<REP>.{t0,t1,mem,place,run.log}; DONE-<REP> at the end.
R=/ceph/ibmi/abi/oliver/fastag-bench; L=$R/logs/placement; mkdir -p $L; REP=$1; shift
for pair in "$@"; do
  B=${pair%%:*}; K=${pair##*:}; P=$L/$B.$K.$REP
  T=$(python3 -I -c "import yaml;print(yaml.safe_load(open('$R/code/config.yaml'))['backends']['$K']['tasks'])")
  if [ -d "$T" ] && [ -n "$(ls -A $T 2>/dev/null)" ]; then mv "$T" "$T.stale.$(date +%s)"; fi
  date +%s > $P.t0
  (cd $R && python3 -I code/bench.py --config code/config.yaml run $B --backend $K > $P.run.log 2>&1)
  PLAN=$(sed -n 's/^plan \(.*\.json\):.*/\1/p' $P.run.log)
  n=0
  while pgrep -u kohlbach -f "[w]orker $PLAN --backend $K" > /dev/null; do
    echo "$(date +%s) $(free -m | awk '/Mem:/{print $3, $7}') $(free -m | awk '/Swap:/{print $3}') $(cut -d' ' -f1-3 /proc/loadavg)" >> $P.mem
    n=$((n + 1))
    if [ $n -eq 4 ]; then
      for pid in $(pgrep -u kohlbach -f "FASTag.bin -in" | head -3); do
        { echo "== pid $pid"; tr '\0' ' ' < /proc/$pid/cmdline | cut -c1-200; echo
          grep -E 'Cpus_allowed_list|Mems_allowed_list|Threads' /proc/$pid/status
          for t in /proc/$pid/task/*; do echo "$(basename $t) $(awk '/Cpus_allowed_list/{print $2}' $t/status) last_cpu=$(awk '{print $39}' $t/stat)"; done | head -40
          numastat -p $pid 2>/dev/null | tail -4; } >> $P.place 2>&1
      done
    fi
    sleep 10
  done
  date +%s > $P.t1
  mv "$T" "$T.$B.$REP"
done
touch $L/DONE-$REP
