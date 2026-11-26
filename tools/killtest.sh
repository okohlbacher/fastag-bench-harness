#!/bin/bash
# Crash test of the local backend (run on an IBMI node, under waitcheck.sh run):
#  species-pilot: SIGKILL every worker while FASTag runs -> no task folder, no .part; rerun sweeps scratch, completes.
#  qc-561:        SIGTERM one worker while FASTag runs   -> handler removes scratch and .part; rerun completes.
# Arguments: BENCH:SIGNAL ... (default species-pilot:KILL qc-561:TERM). Each benchmark then runs a third time, which must skip every task.
set -u
C=/ceph/ibmi/abi/oliver/fastag-bench/code; T=/ceph/ibmi/abi/oliver/fastag-bench/tasks-local
S=/scratch/$USER/fastag-bench-tmp; cd $C
victim() {  # wait (<= 120 s) for a FASTag of this run; print "<worker pid> <task id> <fastag pid>"
  for i in $(seq 600); do
    l=$(pgrep -af "FASTag/FASTag(\.bin)? -in $S/" | head -1)
    if [ -n "$l" ]; then
      p=${l%% *}; id=$(echo "$l" | sed -E "s|.*$S/([0-9a-f]+)\..*|\1|")
      pp=$(ps -o ppid= -p $p | tr -d ' ')
      [ -n "$pp" ] && { echo "$pp $id $p"; return; }
    fi
    sleep 0.2
  done
  echo "none none none"
}
check() {
  echo "  task folder $1: $([ -e $T/$1 ] && echo PRESENT || echo absent)"
  echo "  .part folders: $(ls -d $T/.part-* 2>/dev/null | wc -l)"
  echo "  scratch leftovers of $1: $(ls -d $S/$1.* 2>/dev/null | wc -l)"
  echo "  FASTag processes still running for $1: $(pgrep -fc "$S/$1\.")"
}
for spec in ${@:-species-pilot:KILL qc-561:TERM}; do
  b=${spec%%:*}; SIG=${spec##*:}
  echo "== $b: start a local run, SIG$SIG mid-task ($(date +%T))"
  python3 -I bench.py status $b --backend local
  python3 -I bench.py run $b --backend local > /tmp/killtest-$USER-$b.log 2>&1 &
  RUN=$!
  read w id f <<< "$(victim)"
  echo "  victim: worker pid $w, task $id, FASTag pid $f ($(date +%T))"
  if [ $SIG = KILL ]; then
    pkill -KILL -f "bench.py.*worker.*--backend local"; kill -KILL $RUN 2>/dev/null
  else
    kill -TERM $w
  fi
  sleep 3; check $id
  wait $RUN 2>/dev/null; echo "  first run exit: $?"
  tail -4 /tmp/killtest-$USER-$b.log | sed 's/^/  | /'
  python3 -I bench.py status $b --backend local
  echo "== $b: rerun ($(date +%T))"
  python3 -I bench.py run $b --backend local > /tmp/killtest-$USER-$b.rerun.log 2>&1; echo "  rerun exit: $?"
  grep -E "plan|WORKER_END" /tmp/killtest-$USER-$b.rerun.log | sed 's/^/  | /'
  check $id; python3 -I bench.py status $b --backend local
  echo "== $b: third run, must skip everything"
  python3 -I bench.py run $b --backend local 2>&1 | sed 's/^/  | /'
done
echo KILLTEST_END
