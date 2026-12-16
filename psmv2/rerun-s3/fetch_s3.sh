#!/bin/bash
# w1216 psm-v2 S3 rerun: fetch the 36 frozen S3 files (truth-psmv2.tsv, set S3) with the group's pxd tool into a
# private pxd root on dax scratch (the group mirror lacks them; Ceph quota tight; precedent silac-v5 D1).
# Same PRIDE MD5/size checks by pxd; FTP then HTTPS. Six data sets at a time.
set -u
B=/scratch/kohlbach/w1216-psm-v2; ROOT=$B/pxdroot; DEST=$B/downloads
P=/ceph/ibmi/abi/opt/pxd-mirror/bin/pxd
one() {
  pxd=$1; L="$DEST/.lists/$pxd.txt"
  awk -F'\t' -v p="$pxd" '$1 == p { print $2 }' "$DEST/.lists/all.tsv" > "$L"
  for m in ftp https ftp https; do
    nice -n 10 "$P" --root "$ROOT" get "$pxd" --file-list "$L" --method $m >> "$DEST/.lists/$pxd.get.log" 2>&1 && { echo "$pxd get ok ($m)"; return; }
  done
  echo "$pxd get FAILED"
}
export -f one; export DEST ROOT P
cut -f1 "$DEST/.lists/all.tsv" | sort -u | xargs -P 6 -I{} bash -c 'one {}'
touch "$DEST/FETCH_DONE"
