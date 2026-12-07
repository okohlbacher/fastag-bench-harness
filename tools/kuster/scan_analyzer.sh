#!/bin/bash
# Per-scan analyzer of the RAWs of PXD000865 that mix ITMS and FTMS MS2 (1818_* TMT6: CID ITMS + HCD FTMS per
# precursor; 1834_* iTRAQ: same pairing). OpenMS FileConverter (vendor Thermo reader, the pxd-mirror build) to mzML
# on node scratch, then one row per spectrum: scan, filter-string analyzer (ITMS/FTMS), MS level from the filter.
export DOTNET_ROOT=/ceph/ibmi/abi/opt/pxd-mirror/tools/dotnet-8
A=/ceph/ibmi/abi/oliver/fastag-bench/analysis/kuster-v2/scan-analyzer
FC=/ceph/ibmi/abi/opt/pxd-mirror/tools/openms-develop-70cebcd144-vendor/bin/FileConverter
S=/scratch/kohlbach/kuster-v2-scan-analyzer; mkdir -p $S
one() {
  f=$1; r=$(basename "$f"); r=${r%.*}
  [ -s $A/$r.tsv ] && return 0
  $FC -in "$f" -out $S/$r.mzML -out_type mzML -no_progress -threads 4 > $S/$r.log 2>&1 || { echo "FAIL $r" >> $A/FAILED; return 1; }
  awk '/<spectrum /{match($0,/scan=[0-9]+/); s=substr($0,RSTART+5,RLENGTH-5); got=0}
       /name="filter string"/ && !got {match($0,/value="[^"]*"/); v=substr($0,RSTART+7,RLENGTH-8); split(v,w," ");
         lvl=(v ~ /Full ms2|@/)?2:1; print s"\t"w[1]"\t"lvl; got=1}' $S/$r.mzML > $A/.$r.tsv && mv $A/.$r.tsv $A/$r.tsv
  rm -f $S/$r.mzML
}
export -f one; export A FC S
ls /ceph/ibmi/abi/data/PXD/PXD000865/raw/1818_*.raw /ceph/ibmi/abi/data/PXD/PXD000865/raw/1834_*.RAW | xargs -P 6 -I{} bash -c "one {}"
touch $A/DONE
