#!/bin/bash
# PREREG-psm-v2 G5, G5-D1 (2026-12-03): the first G5 run did not run the anchored step (run_psmv2.py overwrote the
# --tables path before reading it; every predicted run got anchor_table "none"), so its score had no anchored number
# (A1-A5 n/a; F1, F2, N1 come from qc.tsv and census and do not change). The anchored step is run now with the fixed
# runner, then collect and score once more; the first score output is kept as g5/score-run1-no-anchored.
set -u
B=/scratch/kohlbach/psmv2-study; C=$B/code; F=$B/fastag/b710427c/FASTag/FASTag; PY=/ceph/ibmi/abi/oliver/envs/mokapot/bin/python3
cd $B
for f in runs/*/*/*/record.json; do
  python3 -I -c "import json,sys; p=sys.argv[1]; r=json.load(open(p)); (r.pop('anchor_table',None)=='none') and json.dump(r,open(p,'w'),indent=1)" $f
done
for k in 1 2; do python3 -I $C/run_psmv2.py g5/tasks-g5.tsv runs --steps anchored --fastag $F --tables anchors/tables.tsv --workers 8 --threads 16 >> logs/run-g5b.log 2>&1; done
python3 -I $C/collect_psmv2.py truth-psmv2.tsv runs anchors/tables.tsv g5/runs-scoring.tsv > logs/collect.log 2>&1
cat logs/collect.log
nice -n 10 $PY -I $C/score_psmv2.py score g5/runs-scoring.tsv g5/score > logs/score.log 2>&1
cat logs/score.log
echo G5-DONE
