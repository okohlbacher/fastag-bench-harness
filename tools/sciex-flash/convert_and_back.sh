#!/bin/bash
# Stage the wiff files on flash (fetch.ps1: keep MD5-verified relayed files, download the rest from PRIDE), convert all runs on flash (convert.ps1, rerun-safe), then stream the mzMLs and the
# per-run msconvert logs back to Ceph (one tar stream), publish by rename of a .part folder.
set -o pipefail
M1=$HOME/.ssh/cm-bn05; M2=$HOME/.ssh/cm-bfl
ssh -O check -S $M1 ibminode05 2>/dev/null || ssh -fNM -S $M1 -o ControlPersist=4h ibminode05
ssh -O check -S $M2 flash 2>/dev/null || ssh -fNM -S $M2 -o ControlPersist=4h flash
ssh -S $M2 flash 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\user\fastag-bench-sciex\fetch.ps1' || exit 1
ssh -S $M2 flash 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\user\fastag-bench-sciex\convert.ps1'
ssh -S $M2 flash 'type C:\Users\user\fastag-bench-sciex\convert.log'
D=/ceph/ibmi/abi/oliver/fastag-bench/refs/PXD079630
ssh -S $M1 ibminode05 "mkdir -p $D/.msconvert.part"
ssh -S $M2 flash 'tar -czf - -C C:/Users/user/fastag-bench-sciex mzml convert.log md5.tsv convert.ps1' \
  | ssh -S $M1 ibminode05 "tar -xzf - -C $D/.msconvert.part"
rc=$?
echo "TAR_BACK rc=$rc"
[ $rc -eq 0 ] || exit $rc
ssh -S $M1 ibminode05 "cd $D/.msconvert.part && mkdir -p out/logs && for d in mzml/*/; do b=\$(basename \$d); [ -f \$d/DONE ] || continue; mv \$d/*.mzML out/ && cp \$d/msconvert.log out/logs/\$b.msconvert.log; done && cp convert.log convert.ps1 md5.tsv out/logs/ && ls out/*.mzML | wc -l && mv out $D/msconvert-3.0.26175 && echo PUBLISHED"
