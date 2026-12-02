#!/bin/bash
# PREREG-psm-v2 G2: identity gate (frozen FASTag b710427c vs FASTag main ddfd4b0c, same CI recipe) on 10 development
# runs (the first 5 per PXD of the v1 study's identity gate), qc.tsv without the new options; then the new options.
set -u
B=/scratch/kohlbach/psmv2-study; G=$B/g2; M=/scratch/kohlbach/qcval-mzml
mkdir -p $G
RUNS="PXD000561/Adult_Spinalcord_Gel_Elite_67_f19 PXD000561/Adult_Adrenalgland_Gel_Elite_49_f24 PXD000561/Adult_Monocytes_bRP_Elite_33_f02 PXD000561/Adult_CD8Tcells_bRP_Velos_43_f23 PXD000561/Adult_NKcells_Gel_Velos_47_f26 PXD001945/TCGA-AA-A01V-01A-24_W_VU_20121124_A0218_6H_R_FR05 PXD001945/TCGA-AG-A01L-01A-22_W_VU_20130130_A0218_9H_R_FR09 PXD001945/TCGA-AA-3561-01A-22_W_VU_20120809_A0218_1I_R_FR12 PXD001945/TCGA-AA-3864-01A-22_W_VU_20121226_A0218_8D_R_FR04 PXD001945/TCGA-AA-3525-01A-12_W_VU_20121210_A0218_7F_R_FR08"
for v in b710427c ddfd4b0c; do
  for r in $RUNS; do
    o=$G/$v/$(basename $r); mkdir -p $o
    [ -s $o/qc.tsv ] || nice -n 10 $B/fastag/$v/FASTag/FASTag -in $M/$r.mzML -out $o/tags.tsv -qc_out $o/qc.tsv -census -threads 16 -no_progress > $o/log 2>&1 || echo "FAIL $v $r"
  done
done
printf "run\tidentical_except_version\tdiff_rows\n" > $G/identity-gate.tsv
for r in $RUNS; do
  n=$(basename $r)
  d=$(diff <(grep -v -P '^run\tversion\t|^qc\tversion\t|^[a-z]+\tfastag_version\t' $G/b710427c/$n/qc.tsv) <(grep -v -P '^run\tversion\t|^qc\tversion\t|^[a-z]+\tfastag_version\t' $G/ddfd4b0c/$n/qc.tsv) | grep -c '^[<>]')
  printf "%s\t%s\t%s\n" $n $([ "$d" = 0 ] && echo yes || echo no) $d >> $G/identity-gate.tsv
done
# raw diff of the full files (to show which rows differ at all)
for r in $RUNS; do n=$(basename $r); diff $G/b710427c/$n/qc.tsv $G/ddfd4b0c/$n/qc.tsv > $G/$n.qc.diff; done
# new options on development runs (option check, development data only)
o=$G/options; mkdir -p $o
F=$B/fastag/b710427c/FASTag/FASTag
for r in PXD000561/Adult_Spinalcord_Gel_Elite_67_f19 PXD000561/Adult_Adrenalgland_Gel_Elite_49_f24 PXD000561/Adult_Monocytes_bRP_Elite_33_f02 PXD000561/Adult_CD8Tcells_bRP_Velos_43_f23; do
  n=$(basename $r); mkdir -p $o/$n
  nice -n 10 $F -in $M/$r.mzML -out $o/$n/tags.tsv -qc_out $o/$n/qc.tsv -qc_psm_estimate_v2 -census -threads 16 -no_progress > $o/$n/log 2>&1 || echo "FAIL v2 $n"
done
cat $G/identity-gate.tsv
