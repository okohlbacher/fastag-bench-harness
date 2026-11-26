"""Run QC evaluation: reuses features-1.16/qc-full/collect.py unchanged on a view of the task outputs.

Writes qc.tsv (per run: MS1/MS2 counts, analyzers, resolution, charge shares, isobaric kits, tag yield,
redundancy), summary.txt (the script's per-data-set summary without the timing line) and timing.tsv.
"""
import os, shutil
from _common import record, split_timing, vendor


def evaluate(tasks, bm, ev, out, here):
    view = os.path.join(out, ".view"); acc = bm["dataset"]; d = os.path.join(view, "out", acc); os.makedirs(d)
    with open(os.path.join(view, "runs.log"), "w") as log:
        for t in tasks:
            run = t["input"].rsplit(".", 1)[0]; rec = record(t)
            os.symlink(os.path.join(t["out"], "qc.tsv"), os.path.join(d, run + ".qc.tsv"))
            open(os.path.join(d, run + ".done"), "w").close()
            log.write(f"{acc}\t{t['input']}\t0\t{t['size']}\t{rec['stage_s']}\t{rec['wall_s']}\t0\n")
    with open(os.path.join(out, ".summary"), "w") as so:
        vendor(here, "qc-full/collect.py", view, os.path.join(out, ".raw.tsv"), stdout=so)
    split_timing(os.path.join(out, ".raw.tsv"), os.path.join(out, "qc.tsv"), os.path.join(out, "timing.tsv"), ["pxd", "run"])
    with open(os.path.join(out, "summary.txt"), "w") as f:
        f.writelines(l for l in open(os.path.join(out, ".summary")) if "per run:" not in l and " TB" not in l)
    for p in (".raw.tsv", ".summary"):
        os.unlink(os.path.join(out, p))
    shutil.rmtree(view)
