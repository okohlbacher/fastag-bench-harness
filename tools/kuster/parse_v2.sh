#!/bin/bash
# Parse the eight 2026-12-08 zips (read in place) into per-set PSM tables with code/tools/tabb_pepxml.py.
B=/ceph/ibmi/abi/data/PXD/PXD000865/refs/tabb-pepxml; P=$B/psms-2026-12-08
for z in $B/download-2026-12-08/*.zip; do
  s=$(basename $z .zip); s=${s#PXD000865-Kuster-MSFragger-pepXMLs-}
  python3 -I /ceph/ibmi/abi/oliver/fastag-bench/code/tools/tabb_pepxml.py $z $P/$s --procs 32 > $P/$s.log 2>&1 || echo "FAIL $s" >> $P/FAILED
done
touch $P/DONE
