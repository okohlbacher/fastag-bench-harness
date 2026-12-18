#!/bin/bash
set -euo pipefail
# Parse the new 2026-12-09 zips (read in place) with code/tools/tabb_pepxml.py. FTMS-TMT is not parsed again: its
# 169 pepXMLs are the ones of 2026-12-08 (same CRCs). The two mixed sets give one table folder per analyzer.
B=/ceph/ibmi/abi/data/PXD/PXD000865/refs/tabb-pepxml; P=$B/psms-2026-12-09; Z=$B/download-2026-12-09/PXD000865-Kuster-MSFragger-pepXMLs
T="python3 -I /ceph/ibmi/abi/oliver/fastag-bench/code/tools/tabb_pepxml.py"; mkdir -p $P
p() { o=$1; shift; $T "$@" --procs 32 > $P/$o.log 2>&1 || { echo "FAIL $o" >> $P/FAILED; exit 1; }; }
p FTMS-TMTphos $Z-FTMS-TMTphos.zip $P/FTMS-TMTphos
for s in TMT iTRAQ; do
  p FTMS-ITMS-$s-FT $Z-FTMS-ITMS-$s.zip $P/FTMS-ITMS-$s-FT --only='-FT\.pepXML$' --strip=-FT
  p FTMS-ITMS-$s-IT $Z-FTMS-ITMS-$s.zip $P/FTMS-ITMS-$s-IT --only '^[^-]*\.pepXML$'
done
touch $P/DONE
