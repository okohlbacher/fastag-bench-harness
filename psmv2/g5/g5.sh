#!/bin/bash
# PREREG-psm-v2 G5: frozen FASTag on predicted, series and S5 runs (predicted and series-predicted runs also with their
# project's anchor table), collect, score once. Runs after the anchor tables are committed (G4).
set -u
B=/scratch/kohlbach/psmv2-study; C=$B/code; F=$B/fastag/b710427c/FASTag/FASTag; PY=/ceph/ibmi/abi/oliver/envs/mokapot/bin/python3
cd $B; mkdir -p g5
printf "set\trole\tpxd\tfile\tcls\tcam\tlabel\n" > g5/tasks-g5.tsv
awk -F'\t' 'BEGIN{OFS="\t"} NR>1 && $7=="ok" && ($2=="predicted" || $2=="s5") {print $1,$2,$4,$6,$8,$13,$14}' truth-psmv2.tsv >> g5/tasks-g5.tsv
for k in 1 2; do python3 -I $C/run_psmv2.py g5/tasks-g5.tsv runs --steps fastag,anchored --fastag $F --tables anchors/tables.tsv --workers 8 --threads 16 >> logs/run-g5.log 2>&1; done
python3 -I $C/collect_psmv2.py truth-psmv2.tsv runs anchors/tables.tsv g5/runs-scoring.tsv > logs/collect.log 2>&1
cat logs/collect.log
nice -n 10 $PY -I $C/score_psmv2.py score g5/runs-scoring.tsv g5/score > logs/score.log 2>&1
cat logs/score.log
echo G5-DONE
