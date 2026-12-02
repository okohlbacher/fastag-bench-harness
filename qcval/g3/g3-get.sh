#!/bin/bash
set -u
P=/ceph/ibmi/abi/opt/pxd-mirror/bin/pxd
rc=0
nice -n 10 $P get PXD070540 --files '20240703_AST2_EVO3_PRI_60SPD_8cmPepSep_X1913_P377_R1315_S1.raw' '20240725_AST2_EVO3_PRI_60SPD_8cmPepSep_X1954_P377_R1366_S_006.raw' '20250114_AST2_EVO3_60SPD_8cmPS_P307_R1466_X2395_E00000316_H9_S224.raw' || rc=1
nice -n 10 $P get PXD070324 --files '20241018_AST1_Evo7_AHK_100SPD_Cohort_neat250X_PPP_36.raw' '20250204_AST1_Evo7_EaS_ES8cm-C10_OOE_22min_PerCP-R-50_500ng_E06_056.raw' '20250414_AST1_Evo7_EaS_ES8cm-C10_OOE_22min_SER-72_PerCAN_500ng_074.raw' || rc=1
nice -n 10 $P get PXD074553 --files 'FleR_1DE04_lect-B_1_Slot1-19_01_2811.d.zip' 'FleR_1DE04_lect-non-B_4_Slot1-22_01_2814.d.zip' 'FleR_1DE04_sans-lect_pool_7-8-9_Slot1-25_01_2847.d.zip' || rc=1
nice -n 10 $P get PXD077382 --files '2020-10-08_SC03_DA1-2.d.zip' '2020-11-19_SC06_BR6_PVN_2_5_m_crown_ether_new_capillary_BR7.d.zip' '20251105_CJ04_kgluc_1-2_1.d.zip' || rc=1
nice -n 10 $P get PXD082336 --files '09abril24_AnaEJulia_C12_2ug.raw' '12abril24_AnaEJulia_C15_2ug.raw' '15abril24_AnaEJulia_C27_2ug.raw' || rc=1
nice -n 10 $P get PXD078397 --files 'KO-1.raw' 'KO-5.raw' 'WT-5.raw' || rc=1
nice -n 10 $P get PXD084665 --files 'EVs_D21_R1.raw' 'Secretome_D28_R1.raw' 'Tissue_D35_R3.raw' || rc=1
nice -n 10 $P get PXD083028 --files '20220106_QE5_YABH_RDS3363_PlasmaProt_Mouse_GDF15_DDALib_NonDe_F01.raw' '20220106_QE5_YABH_RDS3363_PlasmaProt_Mouse_GDF15_DDALib_Proteominer_F01.raw' '20220106_QE5_YABH_RDS3363_PlasmaProt_Mouse_GDF15_DDALib_Proteominer_F20.raw' || rc=1
exit $rc
