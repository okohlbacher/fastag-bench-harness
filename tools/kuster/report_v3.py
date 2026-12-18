"""Headline table of KUSTER-PXD000865-v3.md: the sets changed by D. Tabb's archives of 2026-12-09.

    python3 -I report_v3.py TABLES_DIR > headline.md      (TABLES_DIR = results/kuster-tables-v3)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report_v2

report_v2.SETS = [("ftms-tmt", "FTMS TMT (169)"), ("ftms-tmt-labelled", "FTMS TMT, labelled (159)"),
                  ("ftms-tmtphos", "FTMS TMT phospho (0267)"), ("ftms-tmt6", "1818 TMT6, Orbitrap MS2"),
                  ("itms-tmt6", "1818 TMT6, ion-trap MS2"), ("ftms-itraq1834", "1834 iTRAQ, Orbitrap MS2"),
                  ("itms-itraq", "1834 + 0689 iTRAQ, ion-trap MS2")]
report_v2.main()
