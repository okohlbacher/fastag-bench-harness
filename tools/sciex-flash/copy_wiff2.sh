#!/bin/bash
# Relay the 108 mirrored wiff/wiff.scan files (54 PXD079630 runs) to flash as ONE tar stream over two
# multiplexed ssh connections (the gateway refused us for opening too many connections on 2026-11-26).
set -o pipefail
S=/private/tmp/claude-501/-Users-kohlbach-AI-OpenMS-Tools-FASTag-work-FASTag/580464ef-d071-47d4-8b4f-fa47575fa340/scratchpad
cd $S
M1=$HOME/.ssh/cm-bn05; M2=$HOME/.ssh/cm-bfl
ssh -fNM -S $M1 -o ControlPersist=4h ibminode05
ssh -fNM -S $M2 -o ControlPersist=4h flash
scp -q -o ControlPath=$M1 wifflist.txt ibminode05:/tmp/sciex-wifflist.txt
ssh -S $M1 ibminode05 'cd /ceph/ibmi/abi/data/PXD/PXD079630/raw && tar -cf - -T /tmp/sciex-wifflist.txt' \
  | ssh -S $M2 flash 'tar -xf - -C C:/Users/user/fastag-bench-sciex/wiff'
rc=$?; echo "TAR_END rc=$rc"; exit $rc
