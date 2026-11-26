#!/bin/bash
# Relay the last 45 missing wiff files (LF-only list) from the mirror to flash; tar errors on either side fail the job.
set -o pipefail
S=/private/tmp/claude-501/-Users-kohlbach-AI-OpenMS-Tools-FASTag-work-FASTag/580464ef-d071-47d4-8b4f-fa47575fa340/scratchpad
M1=$HOME/.ssh/cm-bn05; M2=$HOME/.ssh/cm-bfl
ssh -O check -S $M1 ibminode05 2>/dev/null || ssh -fNM -S $M1 -o ControlPersist=4h ibminode05
ssh -O check -S $M2 flash 2>/dev/null || ssh -fNM -S $M2 -o ControlPersist=4h flash
grep -c $'\r' $S/relay_half.txt && { echo "list has CR"; exit 2; }
scp -q -o ControlPath=$M1 $S/relay_half.txt ibminode05:/tmp/sciex-relay-half.txt || exit 1
ssh -S $M1 ibminode05 'cd /ceph/ibmi/abi/data/PXD/PXD079630/raw && tar -cf - -T /tmp/sciex-relay-half.txt' \
  | ssh -S $M2 flash 'tar -xf - -C C:/Users/user/fastag-bench-sciex/wiff'
rc=$?; echo "RELAY_END rc=$rc"; exit $rc
