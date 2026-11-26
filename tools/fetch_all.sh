#!/bin/bash
# Fetch every planned file list with pxd (Globus first, FTP/HTTPS fallback, MD5-verified). Rerun-safe.
cd /ceph/ibmi/abi/oliver/fastag-bench/fetch
P=/ceph/ibmi/abi/opt/pxd-mirror/bin/pxd; rc=0
for l in PXD000001 PXD045734 PXD001945 PXD069532 PXD067551 PXD079630 PXD046053 PXD031575 PXD040281; do
  [ -s $l.fetch.txt ] || continue
  echo "== $l $(date)"; $P get $l --file-list $l.fetch.txt 2>&1 | tail -5 || rc=1
done
echo "FETCH_END rc=$rc $(date)"; exit $rc
