#!/bin/bash
# After the fetch job: refresh the survey and write all manifests (sha256 of the external mzML included).
B=/ceph/ibmi/abi/oliver/fastag-bench; cd $B
until [ -e ~/.claude-jobs/run/bench-fetch.exit ]; do sleep 120; done
echo "fetch exit $(cat ~/.claude-jobs/run/bench-fetch.exit)"
python3 -I code/tools/survey.py survey-after.tsv PXD045734 PXD040281 PXD000561 PXD000865 PXD001945 PXD079630 PXD069532 PXD045390 PXD046053 PXD031575 PXD067551 PXD000001
python3 -I code/tools/fetch_plan.py survey-after.tsv code/datasets fetch-remaining
python3 -I code/tools/manifest.py code/datasets manifests
echo AFTER_FETCH_DONE
