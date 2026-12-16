#!/bin/bash
# w1216 psm-v2: binary identity on development mzML (not study data): frozen b710427c vs release 1.18.1,
# the frozen command (-qc_psm_estimate_v2 -census) and the anchored command (-qc_psm_calibration <table>).
set -u
B=/scratch/kohlbach/w1216-psm-v2; G=$B/identity-dev; mkdir -p $G
RUNS="/scratch/kohlbach/gate-in/PXD003531/20130611_QE3_UPLC10_CFR_SA_OC_T_NO_03_01_01.mzML /scratch/kohlbach/gate-in/PXD014764/20190412_KEH_HF_SA_ANW_R11_100419_CNOT_R1_f008.mzML /scratch/kohlbach/gate-in/PXD040407/Hog1p_WT_Rep3_Chymo_5uL.mzML /scratch/kohlbach/gate-in/PXD004541/HF1_201501212_GM_RJ1511D_TMT10_hpHRP_DMSO1_2p5ug_4uL_fr02.mzML /scratch/kohlbach/gate-in/PXD010783/KristenJeff_p53_mod_AspN_03_02_07.mzML"
for v in b710427c 1.18.1; do
  F=$B/fastag/$v/FASTag/FASTag
  for r in $RUNS; do
    n=$(basename $r .mzML); o=$G/$v/$n; mkdir -p $o
    [ -s $o/qc.tsv ] || nice -n 10 $F -in $r -out $o/tags.tsv -qc_out $o/qc.tsv -qc_psm_estimate_v2 -census -threads 16 -no_progress > $o/log 2>&1 || echo "FAIL $v $n"
    for t in PXD078552 PXD067838; do
      [ -s $o/qc-anch-$t.tsv ] || nice -n 10 $F -in $r -out $o/tags-anch-$t.tsv -qc_out $o/qc-anch-$t.tsv -qc_psm_estimate_v2 -census -qc_psm_calibration $B/code/$t.psm_calibration.tsv -threads 16 -no_progress > $o/log-anch-$t 2>&1 || echo "FAIL anch $v $n $t"
    done
  done
done
printf "run\tfile\tidentical\tdiff_rows_excl_version\tdiffering_keys\n" > $G/identity.tsv
for r in $RUNS; do
  n=$(basename $r .mzML)
  for f in tags.census.tsv tags.tsv; do
    cmp -s $G/b710427c/$n/$f $G/1.18.1/$n/$f && s=yes || s=no
    printf "%s\t%s\t%s\t\t\n" $n $f $s >> $G/identity.tsv
  done
  for f in qc.tsv qc-anch-PXD078552.tsv qc-anch-PXD067838.tsv; do
    flt() { grep -v -P '^run\tversion\t|^qc\tversion\t|^[a-z]+\tfastag_version\t' "$1"; }
    d=$(diff <(flt $G/b710427c/$n/$f) <(flt $G/1.18.1/$n/$f) | grep -c '^[<>]')
    keys=$(diff <(flt $G/b710427c/$n/$f) <(flt $G/1.18.1/$n/$f) | grep '^[<>]' | awk -F'\t' '{print substr($1,3)":"$2}' | sort -u | tr '\n' ',')
    printf "%s\t%s\t%s\t%s\t%s\n" $n $f $([ "$d" = 0 ] && echo yes || echo no) $d "$keys" >> $G/identity.tsv
  done
done
cat $G/identity.tsv
echo IDENTITY-DEV-DONE
