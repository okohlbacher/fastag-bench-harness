#!/bin/bash
# PREREG-psm-v2 G3, continued (G3-D2, 2026-12-03): the remaining eligible runs of the projects still in play are fetched
# and header-checked in one batch (runs-prescreen/; header only, no search); their failures are copied into runs/, and the
# frozen planner then takes the next passing run in name order. Same rule, fewer rounds. Then rounds 6+ as g3.sh.
set -u
B=/scratch/kohlbach/psmv2-study; C=$B/code; cd $B
while pgrep -f "run_psmv2.py plan/tasks-round5.tsv" > /dev/null; do sleep 60; done
python3 -I $C/plan_psmv2.py $C/manifest-psmv2.tsv $C/eligible-psmv2.tsv runs plan > plan/round6pre.log 2>&1
python3 -I $C/untried.py plan/tasks-prescreen.tsv
for k in 1 2; do python3 -I $C/fetch_psmv2.py plan/tasks-prescreen.tsv inputs/cache downloads --workers 12 >> logs/fetch-prescreen.log 2>&1; done
python3 -I $C/run_psmv2.py plan/tasks-prescreen.tsv runs-prescreen --steps header --workers 16 --threads 4 > logs/run-prescreen.log 2>&1
python3 -I $C/sync_prescreen.py runs-prescreen runs
for i in 6 7 8 9 10 11 12 13 14 15; do
  python3 -I $C/plan_psmv2.py $C/manifest-psmv2.tsv $C/eligible-psmv2.tsv runs plan > plan/round$i.log 2>&1
  cat plan/round$i.log
  cp plan/replacements.tsv plan/replacements-round$i.tsv
  n=$(($(wc -l < plan/tasks-pending.tsv) - 1))
  [ "$n" -le 0 ] && break
  cp plan/tasks-pending.tsv plan/tasks-round$i.tsv
  for k in 1 2; do python3 -I $C/fetch_psmv2.py plan/tasks-round$i.tsv inputs/cache downloads --workers 12 >> logs/fetch-round$i.log 2>&1; done
  for k in 1 2; do python3 -I $C/run_psmv2.py plan/tasks-round$i.tsv runs --steps header,sage --workers 6 --threads 16 --fasta-map fasta-map.tsv >> logs/run-g3-round$i.log 2>&1; done
done
python3 -I $C/plan_psmv2.py $C/manifest-psmv2.tsv $C/eligible-psmv2.tsv runs plan
python3 -I $C/truth_psmv2.py plan/runs-current.tsv runs $C/manifest-psmv2.tsv truth-psmv2.tsv
sha256sum truth-psmv2.tsv
echo G3-DONE
