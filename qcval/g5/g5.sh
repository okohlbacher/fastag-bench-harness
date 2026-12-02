#!/bin/bash
# G5: frozen FASTag on the test/series runs, comparison estimate, assemble, score once.
set -u
B=/scratch/kohlbach/qcval; C=$B/code; PY=/ceph/ibmi/abi/oliver/envs/mokapot/bin/python3
cd $C
python3 -I run_qcval.py g4-tasks-final.tsv $B/runs --steps header,fastag --workers 8 --threads 16 --fasta-map ../fasta-map.tsv
mkdir -p $B/features $B/models $B/g5
cp /ceph/ibmi/abi/oliver/fastag-bench/qc-validation/features/sump-*.pkl $B/models/
awk -F'\t' 'NR>1 && $6=="ok"{print $4"\t"$2"\t"$3"\t"$7}' $B/truth-qcval.tsv > $B/g5/ok-runs.txt
# run, pxd, stratum, class
printf "run\tclass\tfeatures\n" > $B/g5/sump-runs.tsv
while IFS=$'\t' read role pxd stem cls; do :; done < /dev/null
awk -F'\t' 'NR>1 && $6=="ok"{print $4"\t"$2"\t"$1"\t"$7}' $B/truth-qcval.tsv | while IFS=$'\t' read role pxd run cls; do
  echo "$role $pxd $run $cls"
done | xargs -P 16 -L 1 bash -c 'role=$0; pxd=$1; run=$2; cls=$3; o=/scratch/kohlbach/qcval/features/$run.tsv.gz; [ -s $o ] || nice -n 10 /ceph/ibmi/abi/oliver/envs/mokapot/bin/python3 -I /scratch/kohlbach/qcval/code/sump_qcval.py features /scratch/kohlbach/qcval/runs/$role/$pxd/$run /scratch/kohlbach/qcval-work/$role/$pxd/$run $run $o || echo FEATFAIL $run'
awk -F'\t' 'NR>1 && $6=="ok" && $7!="Astral"{print $1"\t"$7"\t/scratch/kohlbach/qcval/features/"$1".tsv.gz"}' $B/truth-qcval.tsv >> $B/g5/sump-runs.tsv
nice -n 10 $PY -I sump_qcval.py predict $B/models $B/g5/sump-runs.tsv $B/g5/sump-pred.tsv
python3 -I assemble_qcval.py $B/truth-qcval.tsv $B/runs $B/g5/sump-pred.tsv $B/g5/runs-scoring.tsv
nice -n 10 $PY -I score_qcval.py score $B/g5/runs-scoring.tsv /ceph/ibmi/abi/oliver/fastag-bench/qc-validation/g3/calibration-qcval.tsv $B/g5/score
cat $B/g5/score/verdict.txt
