#!/bin/bash
# PREREG-psm-v2 G4: frozen FASTag on the anchor runs only, then tools/psm_anchor.py per project (anchors_psmv2.py).
# Runs after the truth table is committed (G3). No FASTag run on a predicted, series-predicted or S5 run here.
set -u
B=/scratch/kohlbach/psmv2-study; C=$B/code; F=$B/fastag/b710427c/FASTag/FASTag; cd $B
mkdir -p g4
printf "set\trole\tpxd\tfile\tcls\tcam\tlabel\n" > g4/tasks-g4.tsv
awk -F'\t' 'BEGIN{OFS="\t"} NR>1 && $7=="ok" && $2=="anchor" {print $1,$2,$4,$6,$8,$13,$14}' truth-psmv2.tsv >> g4/tasks-g4.tsv
python3 -I $C/run_psmv2.py g4/tasks-g4.tsv runs --steps fastag --fastag $F --workers 8 --threads 16 > logs/run-g4.log 2>&1
python3 -I $C/run_psmv2.py g4/tasks-g4.tsv runs --steps fastag --fastag $F --workers 8 --threads 16 >> logs/run-g4.log 2>&1
python3 -I $C/anchors_psmv2.py truth-psmv2.tsv runs $C/g2/psm_anchor-b710427c.py \
  $B/fastag/b710427c/FASTag/share-FASTag-digest/psm_calibration_v2.tsv anchors > logs/anchors.log 2>&1
cat logs/anchors.log; cut -f1-5 anchors/tables.tsv
echo G4-DONE
