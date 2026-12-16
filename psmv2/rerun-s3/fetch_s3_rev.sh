#!/bin/bash
# Second pass in parallel to fetch_s3.sh: the same files per data set in reverse order (pxd's per-file locks keep the
# two passes off the same file). Same tool, root and checks.
set -u
B=/scratch/kohlbach/w1216-psm-v2; ROOT=$B/pxdroot; DEST=$B/downloads
P=/ceph/ibmi/abi/opt/pxd-mirror/bin/pxd
one() {
  pxd=$1; L="$DEST/.lists/$pxd.rev.txt"
  awk -F'\t' -v p="$pxd" '$1 == p { print $2 }' "$DEST/.lists/all.tsv" | tac > "$L"
  for m in ftp https ftp https; do
    nice -n 10 "$P" --root "$ROOT" get "$pxd" --file-list "$L" --method $m >> "$DEST/.lists/$pxd.rev.get.log" 2>&1 && { echo "$pxd rev get ok ($m)"; return; }
    sleep 30
  done
  echo "$pxd rev get not complete (see log)"
}
export -f one; export DEST ROOT P
cut -f1 "$DEST/.lists/all.tsv" | sort -u | xargs -P 6 -I{} bash -c 'one {}'
touch "$DEST/FETCH_REV_DONE"
