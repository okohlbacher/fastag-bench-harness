#!/bin/bash
# Kuster PXD000865 v3 (D. Tabb's archives of 2026-12-09): parse the new pepXMLs, refresh the manifest, evaluate the
# changed sets and write their table rows (output/tabb-pepxml/KUSTER-PXD000865-v3.md). No tagging: the FASTag 1.19.0
# tasks of tagyield-kuster2-tag284 are reused. Run on data:  tools/kuster/eval_v3.sh
R=/ceph/ibmi/abi/oliver/fastag-bench; T=$R/results/kuster-tables-v3; mkdir -p $T; cd $R || exit 1
X=/ceph/ibmi/abi/data/PXD/PXD000865/refs/tabb-pepxml
PY=/ceph/ibmi/abi/oliver/envs/mokapot/bin/python3
RATES="pandey:0.526985399309074:0.2044335358480547 cptac:0.5100757128319978:0.11374489130087595"
UNLAB='^(0277_F1_R1_P76637B0[1-8]|0277_F1_R1_P76637B16|0299_F1_R1_P77628B01)_TMT8$'
rc=0
[ -e $X/psms-2026-12-09/DONE ] || code/tools/kuster/parse_v3.sh || exit 1
[ -e $X/psms-2026-12-09/FAILED ] && { echo "parse failed" >&2; touch $T/DONE; exit 1; }
python3 -I code/tools/manifest.py code/datasets manifests PXD000865 > $T/manifest.log 2>&1 || { touch $T/DONE; exit 1; }
python3 -I code/tools/kuster/console_v2.py $X/extracted-2026-12-09 > $T/console_per_run.tsv 2> $T/console.log
for s in ftms-tmt ftms-tmtphos ftms-tmt6 itms-tmt6 ftms-itraq1834 itms-itraq; do
  B=tagyield-kuster3-$s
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
echo $rc > $T/RC; touch $T/DONE
exit $rc
