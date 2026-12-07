#!/bin/bash
# Kuster PXD000865 v2 (D. Tabb's complete searches of 2026-12-07): evaluate every set and write the table rows
# (output/tabb-pepxml/KUSTER-PXD000865-v2.md). Run on data under waitcheck.sh after tagyield-kuster2-tag284:
#   tools/kuster/eval_v2.sh
# Two-bin rates fixed beforehand: all of Pandey (Orbitrap MS2) and all of CPTAC 1.16.6 (ion-trap MS2), as in v1.
R=/ceph/ibmi/abi/oliver/fastag-bench; T=$R/results/kuster-tables-v2; mkdir -p $T; cd $R || exit 1
PY=/ceph/ibmi/abi/oliver/envs/mokapot/bin/python3
RATES="pandey:0.526985399309074:0.2044335358480547 cptac:0.5100757128319978:0.11374489130087595"
UNLAB='^(0277_F1_R1_P76637B0[1-8]|0277_F1_R1_P76637B16|0299_F1_R1_P77628B01)_TMT8$'
rc=0
for s in ftms-labelfree ftms-chymo ftms-lysc ftms-itraq ftms-silac3 ftms-tmt itms-itraq itms-labelfree orbi-all; do
  B=tagyield-kuster2-$s
  python3 -I code/bench.py --config code/config.yaml evaluate $B > $T/$s.evaluate.log 2>&1
  out=$(head -1 $T/$s.evaluate.log)
  out=${out#exists: }
  [ -d "$out" ] || { echo "evaluate failed: $s" >&2; rc=1; continue; }
  echo "$out" > $T/$s.result_dir
  $PY -I code/tools/tagyield_table.py $out $T/$s --rates $RATES > $T/$s.log 2>&1 || rc=1
  if [ $s = ftms-tmt ]; then
    $PY -I code/tools/tagyield_table.py $out $T/ftms-tmt-labelled --rates $RATES --exclude "$UNLAB" > $T/ftms-tmt-labelled.log 2>&1 || rc=1
  fi
done
touch $T/DONE
exit $rc
