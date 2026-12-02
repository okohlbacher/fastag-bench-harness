#!/bin/bash
set -u
P=/ceph/ibmi/abi/opt/pxd-mirror/bin/pxd
C=/ceph/ibmi/abi/oliver/fastag-bench/qc-validation/code
nice -n 10 $P get PXD068827 --files '202405022_EXPL5_EVO10_60SPD_TSB_SA_LysC100_TrypsinON_01.raw' '20240508_EXPL5_EVO5_60SPD_TSB_SA_LysC_Promega_240min_01.raw' '20241003_EXPL5_Evo1_ML_LysC_UREA_6M_AL_HeLa_04.raw'
nice -n 10 $P get PXD061105 --files '20250129_AST5_Evo5_IO5cm_ML_80SPD_2Th2-5ms_Prot_HeLa_OTPISA_AKT_1uM_01.raw' '20250129_AST5_Evo5_IO5cm_ML_80SPD_2Th2-5ms_Prot_HeLa_OTPISA_SP60_1uM_03.raw' '20250209_AST1_Evo7_ES8cm_ML_22min_OT-PISA_SCC25_Tha_5uM_4.raw'
nice -n 10 $P get PXD077038 --files '240605_Veronica_100_2_Slot2-31_1_7795.d.zip' '240605_Veronica_51_2_Slot1-31_1_7711.d.zip' '240605_Veronica_97_2_Slot2-30_1_7793.d.zip'
nice -n 10 $P get PXD086642 --files '32_PEG_8000_1.raw' 'NIBRT_51_qs21_2.raw' 'noAddition_3.raw'
cd $C && python3 -I run_qcval.py g3-tasks-repl.tsv ../runs --workers 6 --threads 16 --fasta-map ../fasta-map.tsv
