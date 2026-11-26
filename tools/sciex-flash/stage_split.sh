#!/bin/bash
# Stage the 91 missing wiff files on flash by two paths at once: PRIDE HTTPS on flash (first 46, one at a
# time) and a tar relay from the mirror through this Mac (last 45). Then convert_and_back.sh verifies all
# 108 against PRIDE MD5, fills any gap, converts and copies back.
S=/private/tmp/claude-501/-Users-kohlbach-AI-OpenMS-Tools-FASTag-work-FASTag/580464ef-d071-47d4-8b4f-fa47575fa340/scratchpad
M1=$HOME/.ssh/cm-bn05; M2=$HOME/.ssh/cm-bfl
ssh -O check -S $M1 ibminode05 2>/dev/null || ssh -fNM -S $M1 -o ControlPersist=4h ibminode05
ssh -O check -S $M2 flash 2>/dev/null || ssh -fNM -S $M2 -o ControlPersist=4h flash
ssh -S $M2 flash 'taskkill /F /PID 8064' 2>/dev/null
ssh -S $M2 flash 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\user\fastag-bench-sciex\fetch.ps1 -Max 46' > $S/fetch_half.log 2>&1 &
P=$!
scp -q -o ControlPath=$M1 $S/relay_half.txt ibminode05:/tmp/sciex-relay-half.txt
ssh -S $M1 ibminode05 'cd /ceph/ibmi/abi/data/PXD/PXD079630/raw && tar -cf - -T /tmp/sciex-relay-half.txt' \
  | ssh -S $M2 flash 'tar -xf - -C C:/Users/user/fastag-bench-sciex/wiff'
echo "RELAY_END rc=$?"
wait $P; echo "CURL_HALF_END rc=$?"; tail -3 $S/fetch_half.log
exec $S/convert_and_back.sh
