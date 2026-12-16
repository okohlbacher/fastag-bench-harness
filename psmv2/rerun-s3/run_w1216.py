"""Deviation S3-R1: the frozen run_psmv2.py, unchanged, with its path constants pointed at the rerun's tree on dax.

    python3 -I run_w1216.py CODE_DIR STUDY_DIR <run_psmv2.py arguments>
"""
import sys

code, study = sys.argv[1], sys.argv[2]
sys.path.insert(0, code)
import run_psmv2 as r  # noqa: E402

r.STUDY = study
r.SCRATCH = study + "/work"
r.DOWNLOADS = study + "/downloads"
sys.argv = [sys.argv[0]] + sys.argv[3:]
r.main()
