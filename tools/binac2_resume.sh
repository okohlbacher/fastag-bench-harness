#!/bin/bash
# Continue the BinAC2 runs of 2026-11-27 once the owner's ssh master to BinAC2 is open again (run on the Mac,
# from the repository; never authenticates itself: it only rides ~/.ssh/cm-tu_iisko01@login.binac2...:22).
#  1. re-run the staging arrays (verified files are skipped; the FAILED ones of 7007243/7007244 are retried)
#  2. submit species-046053 (202 runs) and labels-031575 (514 runs) with the plans made on ibminode05
#  3. after the arrays end: sync the task folders back to Ceph (tasks-binac2) and evaluate there
set -euo pipefail
ssh -O check binac2j || { echo "no BinAC2 master socket: ask the owner to log in (ssh binac2)"; exit 2; }
W=/pfs/10/work/tu_iisko01-fastag-bench
P=/tmp/bench-binac2-plans; mkdir -p $P
for p in species-046053-1c7055fe0206 labels-031575-c818a8662208; do
  scp -q ibminode05:/ceph/ibmi/abi/oliver/fastag-bench/code/.slurm/$p/plan.json $P/$p.json
done
case "${1:-stage}" in
  stage)
    ssh -o BatchMode=yes binac2j "for p in species-046053-1c7055fe0206 labels-031575-c818a8662208; do sbatch --parsable --array=0-15 --time=12:00:00 $W/stage.sbatch $W/plans-stage-\$p.json; done" ;;
  submit)
    python3 bench.py run species-046053 --backend binac2 --plan-file $P/species-046053-1c7055fe0206.json
    python3 bench.py run labels-031575 --backend binac2 --plan-file $P/labels-031575-c818a8662208.json ;;
  sync)
    T=/tmp/bench-tasks-binac2; mkdir -p $T
    rsync -a -e "ssh -o BatchMode=yes" --exclude ".part-*" binac2j:$W/tasks/ $T/
    rsync -a $T/ ibminode05:/ceph/ibmi/abi/oliver/fastag-bench/tasks-binac2/
    ssh ibminode05 'cd /ceph/ibmi/abi/oliver/fastag-bench/code && python3 -I bench.py evaluate species-046053 --backend binac2-results && python3 -I bench.py evaluate labels-031575 --backend binac2-results' ;;
esac
