#!/bin/bash
# PREREG-psm-v2, deviation S3-R1 (DEVIATION-S3-rerun.md): the S3 stratum with FASTag 1.18.1.
#   rerun_s3.sh sage       link + verify inputs, header check and Sage on the 36 runs, truth check
#   rerun_s3.sh anchors    FASTag 1.18.1 on the 18 anchor runs, b710427c census identity on 2 of them, anchor tables
#   rerun_s3.sh predicted  (after the tables are committed) FASTag 1.18.1 on the 18 predicted runs (+ anchored),
#                          collect, bin check, merge with the committed G5 rows of the other sets, score once
set -u
B=/scratch/kohlbach/w1216-psm-v2; C=$B/code; R=$C/rerun-s3; cd $B
F=$B/fastag/1.18.1/FASTag/FASTag; F0=$B/fastag/b710427c/FASTag/FASTag
PY=/ceph/ibmi/abi/oliver/envs/mokapot/bin/python3
export PATH=$B/env7z/bin:$PATH   # dax has no system 7z: conda-forge p7zip 16.02 in a scratch env (stage() unpacks .zip with 7z)
RUN="python3 -I $R/run_w1216.py $C $B"
mkdir -p logs anchors rerun
case "$1" in
sage)
  python3 -I $R/link_verify.py $R/tasks-s3.tsv $C/inputs/filelists $B/pxdroot $B/downloads > logs/link.log 2>&1; echo "link rc=$?"; tail -3 logs/link.log
  for k in 1 2; do $RUN $R/tasks-s3.tsv runs --steps header,sage --workers 4 --threads 16 --fasta-map $C/g3/fasta-map.tsv >> logs/run-sage.log 2>&1; done
  grep DONE logs/run-sage.log | tail -1
  python3 -I $R/check_s3.py $R/truth-s3.tsv runs $C/g5/runs-scoring.tsv none rerun/truth-check.tsv
  echo SAGE-DONE ;;
anchors)
  printf "set\trole\tpxd\tfile\tcls\tcam\tlabel\n" > rerun/tasks-anchors.tsv
  awk -F'\t' 'NR>1 && $2=="anchor"' $R/tasks-s3.tsv >> rerun/tasks-anchors.tsv
  for k in 1 2; do $RUN rerun/tasks-anchors.tsv runs --steps fastag --fastag $F --workers 4 --threads 16 >> logs/run-anchors.log 2>&1; done
  grep DONE logs/run-anchors.log | tail -1
  # census identity on S3 data: the frozen binary once more on 2 anchor runs (its G5 output on them was already scored)
  for x in PXD064672/241212_DR_124_Sh_10_Slot2-45_1_20276 PXD063434/TT_24_07_05_MS24-087_OB3B-1_BA1_1_11066; do
    o=rerun/identity-s3/$(basename $x); mkdir -p $o
    in=$(python3 -I -c "import json,sys; print(json.load(open(sys.argv[1]))['input'])" runs/S3/$x/record.json)
    [ -s $o/qc.tsv ] || nice -n 10 $F0 -in $in -out $o/tags.tsv -qc_out $o/qc.tsv -qc_psm_estimate_v2 -census -threads 16 -no_progress > $o/log 2>&1
    zcat runs/S3/$x/tags.census.tsv.gz | cmp -s - $o/tags.census.tsv && c=identical || c=DIFFERENT
    cmp -s work/S3/$x/tags.tsv $o/tags.tsv && t=identical || t=DIFFERENT
    printf "%s\tcensus %s\ttags %s\tqc rows differing (excl. version): %s\n" $x $c $t \
      "$(diff <(grep -v -P '^run\tversion\t|^qc\tversion\t' $o/qc.tsv) <(grep -v -P '^run\tversion\t|^qc\tversion\t' runs/S3/$x/qc.tsv) | grep '^[<>]' | awk -F'\t' '{print substr($1,3)":"$2}' | sort -u | tr '\n' ',')"
  done > rerun/identity-s3.tsv
  cat rerun/identity-s3.tsv
  python3 -I $C/anchors_psmv2.py $R/truth-s3.tsv runs $C/g2/psm_anchor-b710427c.py \
    $B/fastag/b710427c/FASTag/share-FASTag-digest/psm_calibration_v2.tsv anchors > logs/anchors.log 2>&1
  cat logs/anchors.log; cut -f1-6 anchors/tables.tsv
  echo ANCHORS-DONE ;;
predicted)
  printf "set\trole\tpxd\tfile\tcls\tcam\tlabel\n" > rerun/tasks-predicted.tsv
  awk -F'\t' 'NR>1 && $2=="predicted"' $R/tasks-s3.tsv >> rerun/tasks-predicted.tsv
  for k in 1 2; do $RUN rerun/tasks-predicted.tsv runs --steps fastag,anchored --fastag $F --tables anchors/tables.tsv --workers 4 --threads 16 >> logs/run-predicted.log 2>&1; done
  grep DONE logs/run-predicted.log | tail -1
  python3 -I $C/collect_psmv2.py $R/truth-s3.tsv runs anchors/tables.tsv rerun/runs-scoring-S3.tsv > logs/collect.log 2>&1
  cat logs/collect.log
  python3 -I $R/check_s3.py $R/truth-s3.tsv runs $C/g5/runs-scoring.tsv rerun/runs-scoring-S3.tsv rerun/bin-check.tsv
  python3 -I -c "
import csv,sys
old=list(csv.DictReader(open(sys.argv[1]),delimiter='\t')); new={(r['pxd'],r['run']):r for r in csv.DictReader(open(sys.argv[2]),delimiter='\t')}
cols=list(old[0]); w=csv.DictWriter(open(sys.argv[3],'w'),fieldnames=cols,delimiter='\t',lineterminator='\n'); w.writeheader()
n=0
for r in old:
    if r['set']=='S3': r=new[(r['pxd'],r['run'])]; n+=1
    w.writerow({c:r[c] for c in cols})
print('merged', len(old), 'rows,', n, 'S3 rows replaced')" $C/g5/runs-scoring.tsv rerun/runs-scoring-S3.tsv rerun/runs-scoring-s3rerun.tsv
  nice -n 10 $PY -I $C/score_psmv2.py score rerun/runs-scoring-s3rerun.tsv rerun/score > logs/score.log 2>&1
  cat logs/score.log
  echo PREDICTED-DONE ;;
esac
