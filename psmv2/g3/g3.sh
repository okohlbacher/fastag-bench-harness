#!/bin/bash
# PREREG-psm-v2 G3: fetch (PRIDE SHA-1), header check, conversion, Sage on every selected run, with the frozen
# replacement rule (plan_psmv2.py) applied round by round; then the truth table. No FASTag run here.
set -u
B=/scratch/kohlbach/psmv2-study; C=$B/code; cd $B
while pgrep -f "fetch_psmv2.py plan/tasks-pending.tsv" > /dev/null; do sleep 60; done   # the first fetch, started at G1+
for i in 1 2 3 4 5 6 7 8 9 10; do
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
